"""Upgrade a disposable Lily 0.4.2 copy, test membership in cleanup and preserve portrait history."""
from pathlib import Path
import json
import os
import sys
import tempfile
import shutil
from unittest.mock import patch

install, archive, output = [Path(x).resolve() for x in sys.argv[1:4]]
repo = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(install/'windows'), str(install/'src')]
with tempfile.TemporaryDirectory(prefix='pet-043-retire-') as tmp:
    root = Path(tmp)
    home = root/'CartethyiaPet'
    os.environ.update(LOCALAPPDATA=tmp, PET_PLUS_HOME=str(home), CODEX_HOME=str(root/'codex'))
    import characters as c
    import packparts as pp
    import win_store as store
    import win_catalog
    import vault
    k = 'lily'
    previous = next(r for r in c.read(repo/'characters/index-042.json')['characters'] if r['id']==k)
    assert c.digest(archive)==previous['sha256']
    r = win_catalog.bundled()[k]
    slot = c.base_path(k)
    old = slot/'versions'/r['sourceVersion']
    old.parent.mkdir(parents=True)
    pp.extract(archive,old)
    c.put(slot/'current.json',dict(version=r['sourceVersion']))
    (slot/'use-classic').touch()
    image = next((old/'portraits').glob('*.png'))
    expected = c.digest(image)
    files = [vault.profile('test')/'characters'/k/(kind+'.json') for kind in ('history','memory')]
    for file in files:
        c.put(file,[dict(art=[str(image)])])
    assert store.startup()==[]
    assert store.installed(k)==r['version'] and not (slot/'use-classic').exists()
    active = c.latest_root(k)
    for file in files:
        mapped = Path(c.read(file)[0]['art'][0])
        assert mapped.is_relative_to(active) and c.digest(mapped)==expected
    assert store.install_old(old,r,masters=True)==k
    pp.validate_part(active,store.destination(r,'hd'))
    assert store.cleanup_candidates()==[old]
    lock = home/'instance-sibling.lock'
    lock.write_text(str(os.getppid()))
    assert store.cleanup_candidates()==[]
    lock.unlink()
    sentinel = old/'extra-user-file.txt'
    sentinel.write_text('user')
    assert store.cleanup_candidates()==[] and sentinel.is_file()
    sentinel.unlink()
    assert store.cleanup_candidates()==[old]
    moved=[]
    def relocate(paths):
        for path in paths:
            assert path.is_relative_to(home) and path!=old
            path.rename(root/('isolated-'+str(len(moved))))
            moved.append(path)
    with patch.object(store.legacy,'recycle_verified',relocate):
        store.remove(r,'standard','cartethyia')
    assert not active.exists() and old.is_dir()
    for file in files:
        mapped = Path(c.read(file)[0]['art'][0])
        assert mapped.is_relative_to(file.parent/'stickers') and c.digest(mapped)==expected
    result = dict(original042SHA=True,classicRemoved=True,portraitRelinked=True,offlineMasterExtraction=True,
                  cleanupOnlyVerified=True,otherWindowBlocks=True,extraFileBlocks=True,
                  memoryAndHistoryDetachedOnRemoval=True,recycler='test directory relocation')
    c.put(output,result)
    print(json.dumps(result))
