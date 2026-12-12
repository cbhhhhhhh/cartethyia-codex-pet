"""Independent Windows trust root. Verify every catalog before consuming a URL."""
import base64
import ctypes as ct
import hashlib
import json
from pathlib import Path
import re

import characters as c
import distribution as dist
from packparts import require

PLAYER = '0.4.3'
PLATFORM = 'windows-x64'
KEY = Path(__file__).with_name('windows-rsa.pub')
PIN = KEY.parents[1]/'characters/windows-043.json'
BASE = dist.BASE
SUFFIX = {'standard':'-windows.petpack', 'portable':'-windows-2k.petpart', 'hd':'-hd.petpart'}


def verify(raw, sig):
    """Use BCrypt (Windows CNG). No command interpreter, OpenSSL or network trust fallback."""
    dll = ct.WinDLL('bcrypt')
    alg, key = ct.c_void_p(), ct.c_void_p()
    blob = base64.b64decode(KEY.read_bytes().strip(), validate=True)
    signature = base64.b64decode(sig.strip(), validate=True)
    digest = hashlib.sha256(raw).digest()
    padding = ct.c_wchar_p('SHA256')
    try:
        require(dll.BCryptOpenAlgorithmProvider(ct.byref(alg), 'RSA', None, 0) == 0)
        require(dll.BCryptImportKeyPair(alg, None, 'RSAPUBLICBLOB', ct.byref(key), blob, len(blob), 0) == 0)
        require(dll.BCryptVerifySignature(key, ct.byref(padding), digest, len(digest),
                                          signature, len(signature), 2) == 0,
                '更新目录签名无效，已保留本地文件')
    finally:
        if key: dll.BCryptDestroyKey(key)
        if alg: dll.BCryptCloseAlgorithmProvider(alg, 0)
    doc = json.loads(raw)
    require(doc['platform'] == PLATFORM and doc['schemaVersion'] == 2, '更新目录平台或格式不匹配')
    require(c.version(doc['minimumPlayer']) <= c.version(PLAYER), '请先更新桌宠应用')
    return doc


def check(a, tag, file):
    require(a['file'] == file and a['url'] == BASE + tag + '/' + file, '下载来源与平台不符')
    dist.file_for(a)
    return a


def entries(doc, prev=None):
    require(doc['platform'] == PLATFORM)
    table = {}
    for r in doc['characters']:
        k, v, parts = c.role_id(r['id']), r['version'], r['components']
        require(k not in table and set(parts) == set(SUFFIX) and c.version(v) > c.version(r['sourceVersion']))
        require(r['clips'] == 51 and re.fullmatch('[0-9a-f]{64}', r['timeline']))
        for kind, suffix in SUFFIX.items():
            check(parts[kind], f'pack-{k}-v{v}', k+'-'+v+suffix)
            require(kind == 'standard' or parts[kind]['requires'] == 'standard')
            require(re.fullmatch('[0-9a-f]{64}', parts[kind]['manifest']))
        table[k] = r
    for k, last in (prev or {}).items():
        require(k in table and c.version(table[k]['version']) >= c.version(last['version']), '拒绝目录降级')
        if table[k]['version'] == last['version']:
            require(last == table[k], '已拒绝同版本内容变更')
    return table


def app_asset(doc):
    v, a = doc['version'], doc['asset']
    require(doc['platform'] == PLATFORM and c.version(v) >= c.version(PLAYER), '发行目录平台或版本错误')
    check(a, 'v'+v, f'Codex-Pet-Plus-{v}-Windows-x64-Setup.exe')
    return dict(a, version=v, notes=doc.get('notes','')[:1500], newer=c.version(v)>c.version(PLAYER))


def cached(path):
    item = c.read(path)
    return verify(base64.b64decode(item['body'], validate=True), item['signature'])


def fetch(path):
    data = dist.fetch(dist.REMOTE + path.name)
    sig = dist.fetch(dist.REMOTE + path.name+'.sig', 4096).strip()
    return verify(data, sig), dict(body=base64.b64encode(data).decode(), signature=sig.decode())


def bundled():
    return entries(verify(PIN.read_bytes(), PIN.with_suffix('.json.sig').read_bytes()))


def catalog(refresh=False):
    base = bundled()
    path = c.support()/'updates'/PIN.name
    if path.is_file():
        try:
            base = entries(cached(path), base)
        except (ValueError, KeyError, TypeError, OSError):
            if not refresh: raise ValueError('缓存目录损坏，请重新检查角色更新')
    if refresh:
        doc, pair = fetch(path)
        base = entries(doc, base)
        c.put(path, pair)
    return base


def app(refresh=False):
    path = c.support()/'updates/windows.json'
    before = None
    if path.is_file():
        try:
            before = app_asset(cached(path))
        except (ValueError, KeyError, TypeError, OSError):
            if not refresh: raise
    if not refresh: return before
    doc, pair = fetch(path)
    info = app_asset(doc)
    if before:
        require(c.version(info['version']) >= c.version(before['version']), '拒绝过期更新')
        if info['version'] == before['version']: require(info['sha256'] == before['sha256'])
    c.put(path, pair)
    return info
