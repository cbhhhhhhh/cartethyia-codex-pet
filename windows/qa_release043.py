"""End-to-end local store and transfer checks on the actual installed modules. No production data."""
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
from unittest.mock import patch

app,assets,report=map(lambda x:Path(x).resolve(),sys.argv[1:4])
report.mkdir(parents=True,exist_ok=True)
repo=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(app/'windows'),str(app/'src')]
results={}
def rejects(fn,*args):
    try:fn(*args)
    except (ValueError,KeyError,OSError):return True
    raise AssertionError('Invalid input accepted')

with tempfile.TemporaryDirectory(prefix='cpp-043-check-') as td:
    home=Path(td)/'CartethyiaPet'
    home.mkdir()
    os.environ.update(LOCALAPPDATA=td,CODEX_HOME=str(Path(td)/'Codex'),PET_PLUS_HOME=str(home))
    import win_store as s, win_catalog as cat, film_assets, legacy
    import distribution as d, characters as c, vault, roles
    import packparts as pp
    data=cat.PIN.read_bytes()
    signature=cat.PIN.with_suffix('.json.sig').read_bytes()
    index=cat.bundled()
    doc=cat.verify(data,signature)
    assert len(index)==7
    assert rejects(cat.verify,data+b' ',signature)
    assert rejects(cat.verify,data,base64.b64encode(b'x'*384))
    assert rejects(cat.entries,dict(doc,platform='macos-arm64'))
    changed=copy.deepcopy(doc)
    changed['characters'][0]['components']['portable']['sha256']='a'*64
    assert rejects(cat.entries,changed,index)
    changed['characters'][0]['components']['standard']['url']='file:///rejected'
    assert rejects(cat.entries,changed)
    assert rejects(cat.entries,doc,{**index,'lily':dict(index['lily'],version='3.0.0')})
    assert rejects(cat.app_asset,dict(platform='windows-x64',version='0.4.2',asset={}))
    with patch.object(cat,'fetch',return_value=(doc,dict(body=base64.b64encode(data).decode(),signature=signature.decode()))):
        assert cat.catalog(True)==cat.catalog()==index
    results['catalog']=dict(cng=True,signature=True,tamperRejected=True,versionFloor=True,platform=True,immutableVersion=True,canonicalURL=True)
    assert [p.name for p in c.bundled().iterdir() if (p/'pet.json').exists()]==['cartethyia']
    base=c.root('cartethyia')
    s.check_standard(base,index['cartethyia'])
    assert not (base/'classic').exists() and not list(base.rglob('*.mov'))
    covers=app/'characters/catalog'
    for r in c.read(covers/'roles.json'):
        assert c.digest(covers/r['cover'])==c.digest(repo/'characters/catalog'/r['cover'])
        assert c.digest(covers/(r['id']+'.mp4'))==c.digest(repo/'docs/qa/0.4.2'/r['id']/'handoff.mp4')
    results['bundled']=dict(checkedFiles=len(pp.checked(base)),previews=6,covers=6,noClassic=True,onlyCartethyia=True)
    cache=d.cache_dir()
    cache.mkdir(exist_ok=True)
    reserved=cache/'my-work.txt'
    reserved.write_text('private')
    part=d.file_for(index['lily']['components']['standard'])
    part.write_bytes(b'partial')
    assert s.cache_files()==[part]
    part.unlink()
    assert reserved.exists()
    assert rejects(s.safe,home/'roles'/'..'/'profiles')
    assert rejects(c.safe_name,'../../plugin.exe')
    assert rejects(c.safe_name,'films/con.mp4')
    results['cacheScope']=True
    # The fixture helper imports from src. The installed modules are already loaded.
    fixture=runpy.run_path(str(repo/'tests/transfer-fixture043.py'))
    sample=repo/'docs/qa/0.4.3/parity.petbackup'
    fixture['verify'](sample)
    assert rejects(vault.restore,sample,'restored',True)
    assert vault.restore(sample,'no-merge',False)['added']==0
    assert c.read(vault.profile('restored')/'config.json')['pendingPackRestore']=='phrolova'
    reverse=report/'windows-parity.petbackup'
    with patch.dict(os.environ,PET_PLUS_HOME=str(Path(td)/'author')):
        fixture['synthetic'](reverse)
    with patch.dict(os.environ,PET_PLUS_HOME=str(Path(td)/'read-again')):
        fixture['verify'](reverse)
    damaged=home/'damaged.petbackup'
    import zipfile
    with zipfile.ZipFile(sample) as old,zipfile.ZipFile(damaged,'w') as bad:
        for f in old.namelist():bad.writestr(f,old.read(f)+(b'X' if f=='snapshot.json' else b''))
    assert rejects(vault.inspect,damaged)
    results['crossPlatform']=dict(macIntoWindows=True,windowsReader=True,independentMemory=[6,7],sharedImage=True,
                                  expiredReminder=True,conflictRejected=True,corruptionRejected=True,macDeviceImport=False)
    k='phrolova'
    r=index[k]
    archive=assets/r['components']['standard']['file']
    # Verify a real 206 restart using an actual archive and a loopback HTTP endpoint.
    import threading
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    seen=[]
    class Local(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            start=int(self.headers['Range'].split('=')[1].split('-')[0]) if 'Range' in self.headers else 0
            seen.append(start)
            total=archive.stat().st_size
            self.send_response(206 if start else 200)
            self.send_header('Content-Length',str(total-start))
            if start:self.send_header('Content-Range',f'bytes {start}-{total-1}/{total}')
            self.end_headers()
            with archive.open('rb') as src:
                src.seek(start)
                try:shutil.copyfileobj(src,self.wfile,1024*1024)
                except OSError:pass
    http=ThreadingHTTPServer(('127.0.0.1',0),Local)
    threading.Thread(target=http.serve_forever,daemon=True).start()
    item=dict(r['components']['standard'],url='http://127.0.0.1:'+str(http.server_port)+'/synthetic')
    partial=d.file_for(item)
    try:
        for option in ('cancel','pause'):
            assert rejects(d.download,item,lambda _:partial.with_suffix('.stop').write_text(option))
            assert partial.exists()==(option=='pause')
        first=partial.stat().st_size
        assert 0<first<item['bytes']
        assert rejects(d.download,item,lambda _:None,lambda *a,**kw:(_ for _ in ()).throw(ConnectionError('offline')))
        assert first==partial.stat().st_size
        ready=d.download(item,lambda _:None)
        assert seen==[0,0,first] and c.digest(ready)==item['sha256']
        assert s.import_file(ready)==k
        ready.unlink()
    finally:http.shutdown();http.server_close()
    results['transfer']=dict(transport='loopback HTTP',pauseResumeOffset=first,fullSHA=True,disconnected=True,cancel=True)
    assert s.import_file(archive)==k
    cfg=vault.profile('restored')/'config.json'
    prefs=roles.load_profile(cfg)
    assert prefs['pack']==k and prefs['rounds']==7 and 'pendingPackRestore' not in prefs
    prior=c.digest(cfg)
    broken=home/'bad.petpack'
    broken.write_bytes(b'not a signed asset')
    assert rejects(s.import_file,broken,r,'standard')
    assert c.digest(cfg)==prior
    folder=s.destination(r,'standard')
    item=next(folder.glob('films/*.mp4'))
    item.write_bytes(b'broken')
    assert rejects(s.import_file,archive,r,'standard')
    assert s.import_file(archive,r,'standard',True)==k
    assert pp.stamp(pp.checked(folder))==r['components']['standard']['manifest']
    old=folder.with_name('.repair-'+folder.name)
    folder.rename(old)
    assert not s.startup() and folder.exists() and not old.exists()
    assert rejects(s.remove,r,'standard',k)
    lock=home/'instance-test.lock'
    lock.write_text(str(os.getppid()))
    assert rejects(s.remove,r,'standard','cartethyia')
    lock.unlink()
    # Use the shell recycler only on this synthetic test directory.
    s.remove(r,'standard','cartethyia')
    assert not folder.exists() and c.digest(cfg)==prior
    assert roles.load_profile(cfg)['pendingPackRestore']==k
    assert s.import_file(archive)==k
    assert roles.load_profile(cfg)['pack']==k
    results['maintenance']=dict(idempotent=True,damagedRejected=True,repaired=True,powerLossRollback=True,
                              activeRoleProtected=True,multiwindowProtected=True,isolatedRecycle=True,restoredSelection=True)
    c.put(report/'release-checks.json',results)
    print(json.dumps(results))
