"""Transactional component store. Network, verification and staging stay off the GUI thread."""
import contextlib
import ctypes
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import tomllib
import zipfile

from common import CODEX, ROOT, read
import characters as c
import distribution as dist
import film_assets
import legacy
import packparts as pp
from packparts import require
import vault
import win_catalog as catalog

KINDS = {'standard':'标准画质', 'portable':'便携 2K 高清', 'hd':'透明 MOV 原片'}
MIB = 1048576


def safe(path, parent=None):
    parent = parent or c.support()
    require(path.is_relative_to(parent) and '..' not in path.parts and path.resolve().is_relative_to(parent.resolve()), '无效资源路径')
    item = path
    while True:
        require(not item.is_symlink() and not item.is_junction(), '不能操作链接目录')
        if item == parent: break
        item = item.parent
    return path


def guard_tree(p):
    safe(p)
    for root, dirs, files in os.walk(p):
        for name in dirs + files:
            path = Path(root)/name
            require(not path.is_symlink() and not path.is_junction(), '资源目录内有链接')
    return p


@contextlib.contextmanager
def locked():
    home = c.support()
    home.mkdir(parents=True, exist_ok=True)
    with safe(home/'maintenance-043.lock').open('a+b') as lock:
        try:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise ValueError('另一个窗口正在处理资源，请稍后重试')
        yield


def alone():
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    for file in c.support().glob('instance-*.lock'):
        try: pid = int(file.open('rb').readline())
        except (ValueError,OSError): return False
        if pid == os.getpid(): continue
        handle = kernel.OpenProcess(0x100000, False, pid)
        if handle:
            kernel.CloseHandle(ctypes.c_void_p(handle))
            return False
    return True


def probe(base, tracks=None):
    book = c.read(base/'pet-plus.json')
    f = book['clips'][book['states']['idle']]['file']
    run = subprocess.run([str(ROOT/'FilmDecode.exe'), str((tracks or base)/f),'64','1'],
                         creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, timeout=25)
    require(run.returncode==0 and len(run.stdout)==64*64*4 and max(run.stdout[3::4])>80,
            '视频试播失败，请检查 Windows 媒体功能包，原角色已保留')


def check_standard(folder, rec, play=True):
    meta = c.validate(folder)
    sums = pp.checked(folder)
    if rec:
        require(meta.get('distribution')=='windows-standard' and not (folder/'classic').exists())
        require((meta['id'],meta['version'])==(rec['id'],rec['version']))
        require(pp.stamp(sums)==rec['components']['standard']['manifest'], '角色版本或摘要不符')
        require(meta['timeline']==rec['timeline']==pp.stamp(c.read(folder/'pet-plus.json')), '时间轴不匹配')
    if play and meta.get('motionFormat')==2: probe(folder)
    return meta


def protect_history(role, old, new=None):
    """Detach referenced art before changing a version pointer or removing the pack."""
    for profile in safe(c.support()/'profiles').glob('*'):
        folder = safe(profile/'characters'/role)
        for kind in ('memory','history'):
            path = safe(folder/(kind+'.json'))
            if not path.is_file(): continue
            rows, changed = c.read(path), False
            for row in rows:
                for i, item in enumerate(row.get('art') or []):
                    src = Path(item)
                    if not src.is_relative_to(old) or src.parent.name!='portraits': continue
                    safe(src,old)
                    require(src.is_file(), '旧配图缺失，请先恢复旧资源')
                    dst = new/'portraits'/src.name if new else None
                    if not dst or not dst.is_file() or c.digest(src)!=c.digest(dst):
                        dst = safe(folder/'stickers'/(c.digest(src)+src.suffix))
                        dst.parent.mkdir(exist_ok=True,parents=True)
                        if not dst.exists(): shutil.copyfile(src,dst)
                        require(c.digest(dst)==c.digest(src))
                    row['art'][i] = str(dst)
                    changed = True
            if changed:
                backup = safe(c.support()/'backup/043'/profile.name/role/path.name)
                backup.parent.mkdir(parents=True,exist_ok=True)
                if not backup.exists(): shutil.copyfile(path,backup)
                c.put(path,rows)


def destination(rec, kind):
    role, version = c.role_id(rec['id']), rec['version']
    c.version(version)
    if kind=='standard': return safe(c.base_path(role)/'versions'/version)
    if kind=='portable': return safe(film_assets.hd_root(role,version))
    require(kind=='hd')
    return safe(pp.part_dir(role,version,kind))


def replace(stage, dest, validate, repair=False):
    dest.parent.mkdir(parents=True,exist_ok=True)
    old = dest.with_name('.repair-'+dest.name)
    if old.exists() and not dest.exists(): old.rename(dest)
    if dest.exists():
        guard_tree(dest)
        try:
            validate(dest)
            return
        except (OSError,ValueError,KeyError):
            require(repair and alone() and not old.exists(), '同版本内容不符，请关闭其他伙伴并选择修复')
        dest.rename(old)
    try: stage.rename(dest)
    except BaseException:
        if old.exists(): old.rename(dest)
        raise
    # A damaged folder may contain user files. Retain it for recovery outside active versions.
    if old.exists():
        dst = safe(c.support()/'backup/043/damaged'/str(time.time_ns()))
        dst.parent.mkdir(exist_ok=True,parents=True)
        old.rename(dst)


def activate(stage, r, repair=False):
    m = check_standard(stage,r)
    k, v = m['id'], m['version']
    slot = safe(c.base_path(k))
    old = c.latest_root(k)
    if (old/c.META).is_file():
        previous = c.metadata(old)['version']
        require(c.version(previous)<=c.version(v), '已安装较新版本')
        if v==previous and old==c.bundled()/k:
            check_standard(old,r,False)
            return k
    target = destination(m,'standard')
    def existing(p):
        require(pp.checked(p)==c.read(stage/c.SUMS), '同版本内容冲突')
    replace(stage,target,existing,repair and r is not None)
    if old!=target and (old/c.META).is_file():
        protect_history(k,old,target)
    c.put(slot/'receipts'/(v+'.json'),dict(version=v,manifest=pp.stamp(c.read(target/c.SUMS))))
    c.put(slot/'current.json',dict(version=v))
    safe(slot/'use-classic').unlink(missing_ok=True)
    c.unavailable.discard(k)
    return k


def place(stage,r,kind,repair=False):
    base = c.latest_root(r['id'])
    check_standard(base,r,False)
    def verify(p):
        if kind=='hd': pp.validate_part(base,p)
        else: film_assets.validate_hd(p,base,r)
    verify(stage)
    if kind=='portable': probe(base,stage)
    replace(stage,destination(r,kind),verify,repair)
    return r['id']


def import_file(file, rec=None, kind=None, repair=False, report=lambda text:None):
    file = Path(file)
    require(file.is_file() and 0 < file.stat().st_size<=c.MAX_BYTES)
    known = catalog.catalog()
    report('正在核对签名、版本与 SHA-256…')
    digest = c.digest(file)
    if not rec:
        for item in known.values():
            for key,a in item['components'].items():
                if a['sha256']==digest: rec,kind=item,key
    if rec:
        spec = rec['components'][kind]
        require(known.get(rec['id'])==rec and spec['sha256']==digest and spec['bytes']==file.stat().st_size,
                '角色文件与签名目录不符')
    report('正在解包、检查时间轴和视频…')
    with tempfile.TemporaryDirectory(dir=c.support(), prefix='.stage043-') as td:
        stage=Path(td)/'part'
        if kind=='portable':
            with zipfile.ZipFile(file) as z:
                require(len(z.infolist())==52)
                for info in z.infolist():
                    path=stage/c.safe_name(info.filename)
                    require(info.file_size<=128*MIB)
                    path.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(info) as src,path.open('xb') as dst: shutil.copyfileobj(src,dst,MIB)
        else: pp.extract(file,stage)
        if kind in ('portable','hd'): return place(stage,rec,kind,repair)
        require((stage/c.META).is_file(),'请选择适用于 Windows 的角色包或对应附件')
        m=c.metadata(stage)
        if not rec and m['id'] in known and not m.get('distribution'):
            return install_old(stage,catalog.bundled()[m['id']])
        if not rec:
            require(m['id'].casefold() not in known,'请使用已签名 Windows 角色包，旧版请从「更多」提取')
        return activate(stage,rec,repair)


def install_old(src,r,masters=False):
    k = r['id']
    require(c.metadata(src)['id']==k and pp.stamp(pp.checked(src))==r['sourceManifest'],'旧包内容与 0.4.2 发行记录不符')
    require(shutil.disk_usage(c.support()).free > 1250*MIB,'迁移需要预留约 1.3 GiB')
    with tempfile.TemporaryDirectory(dir=c.support(),prefix='.stage043-') as td:
        work=Path(td)
        pp.split(src,work,r['version'],'windows-standard')
        if masters: return place(work/'hd',r,'hd')
        return activate(work/'standard',r)


def reuse_hd(r):
    k = r['id']
    old = safe(film_assets.hd_root(k,r['sourceVersion']))
    target = destination(r,'portable')
    if not old.exists() or target.exists() or (c.base_path(k)/'portable-removed').exists(): return
    base=c.latest_root(k)
    m=film_assets.validate_hd(guard_tree(old),base,r,legacy=True)
    m.update(version=r['version'],timeline=r['timeline'],component='portable')
    with tempfile.TemporaryDirectory(dir=c.support(),prefix='.stage043-') as td:
        stage=Path(td)/'hd'
        (stage/'films').mkdir(parents=True)
        for item in m['clips'].values():
            name=c.safe_name(item['file'])
            shutil.copyfile(old/name,stage/name)
        c.put(stage/'manifest.json',m)
        place(stage,r,'portable')


def startup():
    issues=[]
    trusted=catalog.bundled()
    cart=c.bundled()/'cartethyia'
    if (cart/c.META).is_file():
        check_standard(cart,trusted['cartethyia'],False)
    try:
        with locked():
            for k,r in catalog.bundled().items():
                try:
                    slot=safe(c.base_path(k))
                    for kind in KINDS:
                        dest=destination(r,kind)
                        prev=dest.with_name('.repair-'+dest.name)
                        if prev.is_dir() and not dest.exists(): guard_tree(prev).rename(dest)
                    source=safe(slot/'versions'/r['sourceVersion'])
                    active=c.latest_root(k)
                    if source.is_dir() and active==source:
                        for file in ('current.json','use-classic'):
                            origin=safe(slot/file)
                            dest=safe(c.support()/'backup/043/characters'/k/file)
                            if origin.is_file() and not dest.exists():
                                dest.parent.mkdir(parents=True,exist_ok=True)
                                shutil.copyfile(origin,dest)
                        install_old(guard_tree(source),r)
                    active=c.latest_root(k)
                    if not (active/c.META).exists(): continue
                    if active!=c.bundled()/k:
                        rec=catalog.catalog()[k]
                        if c.metadata(active)['version']==r['version']: rec=r
                        check_standard(guard_tree(active),rec,False)
                    safe(slot/'use-classic').unlink(missing_ok=True)
                    try: reuse_hd(r)
                    except Exception: issues.append(r['name']+'高清')
                except Exception:
                    issues.append(r['name'])
                    c.unavailable.add(k)
    except (OSError,ValueError): issues.append('角色资源')
    return issues


def installed(k):
    base=c.latest_root(k)
    return read(base/c.META,{}).get('version','')


def cleanup_candidates():
    results=[]
    if not alone(): return results
    for role,r in catalog.bundled().items():
        if installed(role)!=r['version']: continue
        old = safe(c.base_path(role)/'versions'/r['sourceVersion'])
        portable = safe(film_assets.hd_root(role,r['sourceVersion']))
        if not old.is_dir() and not portable.is_dir(): continue
        try:
            active=c.latest_root(role)
            check_standard(active,r)
            if old.exists() and pp.stamp(pp.checked(guard_tree(old)))==r['sourceManifest']:
                if not any(p.name.startswith('.') or (p.name==c.SUMS and p.parent!=old) for p in old.rglob('*')):
                    protect_history(role,old,active)
                    results.append(old)
            if portable.exists():
                film_assets.validate_hd(guard_tree(portable),active,r,True)
                new=destination(r,'portable')
                film_assets.validate_hd(guard_tree(new),active,r)
                probe(active,new)
                results.append(portable)
        except (OSError,ValueError,KeyError): continue
    return results


def removable(r,kind):
    path=destination(r,kind)
    return [path] if path.exists() else []


def remove(r,kind,current):
    role=r['id']
    require(alone(),'请先关闭其他伙伴窗口')
    require(installed(role)==r['version'],'请先更新或修复角色')
    targets=removable(r,kind)
    base=c.latest_root(role)
    if kind=='standard':
        require(current!=role and role!='cartethyia' and base==destination(r,kind),'请先切换到其他角色')
        check_standard(guard_tree(base),r,False)
        protect_history(role,base)
        for add in ('hd','portable'): targets.extend(removable(r,add))
    for path in targets:
        guard_tree(path)
        if path==destination(r,'hd'): pp.validate_part(base,path)
        if path==destination(r,'portable'): film_assets.validate_hd(path,base,r)
        require(not any(f.name.startswith('.') for f in path.rglob('*')), '存在非托管文件，请手动检查')
    require(targets,'未找到已安装的资源')
    legacy.recycle_verified(targets)
    if kind in ('portable','standard'):
        marker=safe(c.base_path(role)/'portable-removed')
        marker.parent.mkdir(parents=True,exist_ok=True)
        marker.touch()
    if kind=='standard':
        safe(c.base_path(role)/'current.json').unlink(missing_ok=True)


def cache_files():
    folder=safe(dist.cache_dir())
    return [f for f in folder.glob('*') if f.is_file() and not f.is_symlink() and (
            re.fullmatch(r'[a-f0-9]{64}\.(part|stop)',f.name) or
            re.fullmatch(r'Codex-Pet-Plus-\d+\.\d+\.\d+-Windows-x64-Setup\.exe',f.name))]


def inventory():
    home=c.support()
    profiles=home/'profiles'
    roots=[c.bundled(),home/'characters',home/'film-2k']
    return dict(standard=legacy.size([roots[0]]+list(roots[1].glob('*/versions/*'))),
                hd=legacy.size([roots[2]]+list(roots[1].glob('*/parts/*/hd'))),
                profiles=legacy.size([profiles,home/'reminders.sqlite3']),
                cache=legacy.size(cache_files()))


def launch_asset(info, file):
    # The signed catalog binds platform, version, name, URL, size, and full file digest.
    require(info==catalog.app() and info['newer'] and file==safe(dist.cache_dir()/info['file']))
    require(file.stat().st_size==info['bytes'] and c.digest(file)==info['sha256'],'安装器校验失败')
    with file.open('rb') as stream: require(stream.read(2)==b'MZ')
    os.startfile(file)


def diagnose(role, profile, broker):
    def row(ok, yes, no):
        return ('正常',yes) if ok else ('故障',no)
    result={}
    try:
        doc=tomllib.loads((CODEX/'config.toml').read_text(encoding='utf-8-sig'))
        name='cartethyia-windows-local'
        plugin=doc.get('plugins',{}).get('pet-plus@'+name,{})
        exists=bool(plugin) and plugin.get('enabled',True) and name in doc.get('marketplaces',{})
        cache=CODEX/'plugins/cache'/name/'pet-plus'
        enabled=any(cache.glob('*/.codex-plugin/plugin.json'))
    except (OSError,ValueError):
        exists=enabled=False
    result['插件注册']=row(exists and enabled,'已注册并启用','重新运行初次向导，确认插件已启用') if exists or (c.support()/'registration.json').exists() else ('未启用','在初次向导中选择注册')
    result['本地事件接口']=row(broker,'已建立当前用户管道','请重新启动桌宠')
    health=read(profile/'events-health.json',{})
    for k,title in [('event','近期事件'),('approval','审批事件')]:
        stamp=health.get(k)
        result[title]=('正常',time.strftime('%m-%d %H:%M:%S',time.localtime(stamp))+
                       (' · Hook' if k=='approval' or health.get('hook')==stamp else ' · 会话记录')) if stamp else (
                       '尚未验证','等待 Codex 实际请求审批' if k=='approval' else '请在 Codex 中开始一项任务')
    try:
        r=catalog.catalog().get(role)
        base=c.latest_root(role)
        if r:
            if installed(role)==catalog.bundled()[role]['version']:r=catalog.bundled()[role]
            check_standard(base,r)
            if destination(r,'hd').exists(): pp.validate_part(base,destination(r,'hd'))
            if destination(r,'portable').exists(): film_assets.validate_hd(destination(r,'portable'),base,r)
        result['角色资源']=('正常','完整 · '+installed(role) if r else '外部图集')
    except Exception: result['角色资源']=('故障','在角色库重新导入或修复')
    return result
