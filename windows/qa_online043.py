"""Post-publication only. Use anonymous GitHub requests in an empty profile."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import time

ap=argparse.ArgumentParser()
ap.add_argument('install',type=Path)
ap.add_argument('out',type=Path)
ap.add_argument('--role',choices=['shorekeeper','lily','denia','phoebe','sigrika','phrolova'])
args=ap.parse_args()
sys.path[:0]=[str(args.install.resolve()/'windows'),str(args.install.resolve()/'src')]

with tempfile.TemporaryDirectory(prefix='qa-release-043-') as tmp:
    root = Path(tmp)
    os.environ.update(LOCALAPPDATA=tmp, CODEX_HOME=str(root/'codex'), PET_PLUS_HOME=str(root/'home'))
    import characters as c
    import win_catalog as catalog
    import win_store as store
    import distribution
    embedded = catalog.bundled()
    info={}
    if not args.role:
        roles=catalog.catalog(True)
        app=catalog.app(True)
        assert roles==embedded and len(roles)==7
        assert app==catalog.app() and app['version']==catalog.PLAYER and not app['newer']
        assert app['sha256']==json.loads((Path(__file__).resolve().parents[1]/'characters/windows.json').read_bytes())['asset']['sha256']
        info.update(verifiedCatalogs=['windows-043.json','windows.json'],roles=len(roles),
                    latest=app['version'],current=True,installerSHA256=app['sha256'])
    else:
        k=args.role
        rec=embedded[k]
        asset=rec['components']['standard']
        assert not store.installed(k)
        file=distribution.file_for(asset)
        with store.locked():
            try:
                distribution.download(asset,lambda msg:file.with_suffix('.stop').write_text('pause'))
            except ValueError as exc:
                assert '暂停' in str(exc)
            offset=file.stat().st_size
            assert 0<offset<asset['bytes']
            print('Paused at',offset,flush=True)
            attempt=0
            while True:
                try:
                    complete=distribution.download(asset,lambda msg:None)
                    break
                except (OSError,ValueError):
                    attempt+=1
                    if attempt>=4:
                        raise
                    time.sleep(attempt*2)
            assert store.import_file(complete,rec,'standard')==k
            store.check_standard(c.latest_root(k),rec)
            assert len(c.read(c.latest_root(k)/'pet-plus.json')['clips'])==51
            info.update(role=k,version=store.installed(k),pausedBytes=offset,downloadedBytes=complete.stat().st_size,
                        sha256=c.digest(complete),probe=True,clips=51,networkRetries=attempt)
    args.out.write_text(json.dumps(info,indent=2),encoding='utf8')
    print(json.dumps(info))
