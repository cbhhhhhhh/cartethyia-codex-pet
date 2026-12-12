"""Operator only. A separate RSA key protected by per-user DPAPI, outside app data."""
import argparse
import base64
import json
import os
from pathlib import Path
import struct
import sys

import win32crypt
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import padding, rsa

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
import characters as c
import win_catalog as catalog


def load(create):
    folder = Path(os.environ['LOCALAPPDATA'])/'PetPlusPublisher'
    folder.mkdir(exist_ok=True)
    private = folder/'windows-rsa.dpapi'
    if not private.exists():
        if not create or catalog.KEY.exists():
            raise RuntimeError('Windows signing identity unavailable. Do not rotate the trust root.')
        key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        raw = key.private_bytes(ser.Encoding.DER, ser.PrivateFormat.PKCS8, ser.NoEncryption())
        with private.open('xb') as out:
            out.write(win32crypt.CryptProtectData(raw, 'PetPlus Windows', None, None, None, 1))
    raw = win32crypt.CryptUnprotectData(private.read_bytes(), None, None, None, 1)[1]
    key = ser.load_der_private_key(raw, None)
    pub = key.public_key().public_numbers()
    blob = struct.pack('<4sIIIII', b'RSA1', 3072, 3, 384, 0, 0) + pub.e.to_bytes(3) + pub.n.to_bytes(384)
    encoded = base64.b64encode(blob)
    if create and not catalog.KEY.exists():
        with catalog.KEY.open('xb') as f:
            f.write(encoded + b'\n')
    if encoded != catalog.KEY.read_bytes().strip():
        raise RuntimeError('Signing key mismatch')
    return key


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--init', action='store_true')
    parser.add_argument('--app', type=Path)
    args = parser.parse_args()
    key = load(args.init)
    path = catalog.PIN
    if args.app:
        path = path.with_name('windows.json')
        a = args.app
        v = catalog.PLAYER
        data = dict(schemaVersion=2, platform=catalog.PLATFORM, minimumPlayer=v, version=v,
                    notes='轻量安装、按需添加角色、跨平台资料迁移与连接诊断。',
                    asset=dict(file=a.name, bytes=a.stat().st_size, sha256=c.digest(a),
                               url=catalog.BASE+'v'+v+'/'+a.name))
        catalog.app_asset(data)
    else:
        data = c.read(path)
        catalog.entries(data)
    raw = (json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode()
    sig = base64.b64encode(key.sign(raw, padding.PKCS1v15(), hashes.SHA256()))
    catalog.verify(raw, sig)
    path.write_bytes(raw)
    path.with_name(path.name+'.sig').write_bytes(sig+b'\n')
    print('Windows verified', path.name, c.digest(path))
