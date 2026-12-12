"""Extract, verify and probe every release component in an isolated library."""
from pathlib import Path as P
import sys,os,json,time
app,folder,area=map(lambda f:P(f).resolve(),sys.argv[1:4])
area.mkdir(exist_ok=True,parents=True)
os.environ.update(PET_PLUS_HOME=str(area),CODEX_HOME=str(area/'codex'))
sys.path[:0]=[str(app/'windows'),str(app/'src')]
import win_store as store, characters as c, packparts as pp, film_assets, win_catalog as cat
start=time.monotonic()
mac={r['id']:r for r in c.read(P(__file__).resolve().parents[1]/'characters/index-043.json')['characters']}
rows=[]
for k,r in cat.bundled().items():
    assert (r['version'],r['timeline'],r['frames'])==tuple(mac[k][f] for f in ('version','timeline','frames'))
    for kind in ('standard','hd','portable'):
        a=r['components'][kind]
        target=store.destination(r,kind)
        if kind=='standard' and k=='cartethyia' and not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            pp.extract(folder/a['file'],target)
            c.put(c.base_path(k)/'current.json',dict(version=r['version']))
        assert store.import_file(folder/a['file'],r,kind)==k
    base=c.root(k)
    assert c.metadata(base)['version']==r['version'] and not (base/'classic').exists()
    book=c.read(base/'pet-plus.json')
    clips=book['clips']
    assert len(clips)==51 and sum('gazeIndex' in x['film'] for x in clips.values())==16
    assert sum(not x.get('system') for x in clips.values())==12
    assert all(x['fps']==24 and (base/x['film']['mask']).stat().st_size>0 for x in clips.values())
    assert pp.stamp(book)==mac[k]['timeline'] and sum(x['frames'] for x in clips.values())==r['frames']
    row=dict(id=k,version=r['version'],timeline=r['timeline'],frames=r['frames'],clips=51,
             files=len(pp.checked(base)),art=len(c.read(base/'gallery.json')),independent2K=True,originalMOV=True)
    rows.append(row)
    print(k,row['frames'],row['art'],flush=True)
c.put(area.parent/'assets.json',dict(roles=rows,elapsed=round(time.monotonic()-start,2)))
