"""Exhaustive directed switching samples, on-disk hit masks and video headers."""
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

install, home, output = [Path(p).resolve() for p in sys.argv[1:4]]
sys.path[:0] = [str(install/'windows'),str(install/'src')]
from film import Film
from film_timeline import Request, Position, Timeline
from PySide6.QtGui import QImage
repo = Path(__file__).resolve().parents[1]
read = lambda f: json.loads(f.read_bytes())
reference = read(repo/'docs/qa/0.4.3/frames.json')
results = {}
probes = []


def metadata(row):
    path, side, n = row
    streams = json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json',
        '-show_entries','stream=codec_name,width,height,nb_frames,r_frame_rate,avg_frame_rate,duration',path],
        creationflags=subprocess.CREATE_NO_WINDOW))['streams']
    assert len(streams)==1
    s=streams[0]
    assert (s['width'],s['height'],s['codec_name'])==(side,2*side,'h264')
    assert Fraction(s['r_frame_rate'])==Fraction(s['avg_frame_rate'])==24
    assert int(s['nb_frames'])==n and abs(24*float(s['duration'])-n)<.001


def change(src, dest, f, mode):
    line = Timeline(clips, book['states']['idle'])
    old = Request(src,mode)
    new = Request(dest,mode)
    line.request(old)
    line.present(Position(old,0))
    line.present(Position(old,f))
    if not line.request(new):
        assert src==dest and mode=='hold' and not line.leaving
        return
    prev = f
    for _ in range(clips[src]['frames']+1):
        pos = line.next()
        assert 0 <= pos.frame < clips[pos.request.key]['frames']
        line.present(pos)
        if not line.leaving:
            assert pos.request==new
            if pos.frame:
                target = clips[dest]['film']['gazeIndex']
                assert mode=='hold' and [prev,target,pos.frame] in clips[src]['film']['gazeJoins']
            return
        assert pos.request==old and pos.frame>prev
        if pos.frame!=prev+1:
            assert [prev,pos.frame] in clips[src]['film']['exits']
        prev=pos.frame
    raise AssertionError('No cut')


for ident in reference:
    slot=home/'characters'/ident
    version=read(slot/'current.json')['version']
    base=slot/'versions'/version
    book=read(base/'pet-plus.json')
    clips=book['clips']
    sectors={v['film']['gazeIndex']:k for k,v in clips.items() if 'gazeIndex' in v['film']}
    assert sorted(sectors)==list(range(16))
    count=0
    for key, spec in clips.items():
        n=spec['frames']
        probes.extend([(base/spec['file'],640,n),(home/'film-2k'/ident/version/spec['file'],2048,n)])
        raw=(base/spec['film']['mask']).read_bytes()
        assert len(raw)==1152*n
        film=SimpleNamespace(mask=raw,timeline=SimpleNamespace())
        for f in range(n):
            frame=raw[f*1152:(f+1)*1152]
            mask=int.from_bytes(frame,'big')
            assert mask and mask.bit_count()<9216
            bit=9216-mask.bit_length()
            x,y=(bit%96+.5)/96,(bit//96+.5)/96
            for flip in (False,True):
                film.timeline.shown=Position(Request(key,flipped=flip),f)
                assert Film.hit(film,1-x if flip else x,y)
                assert not Film.hit(film,.001,.001)
            count+=1
        for other in clips:
            for frame in (0,n//4,n//2,3*n//4,n-1):
                change(key,other,frame,'once')
    assert count==reference[ident]['frames']['standard']==reference[ident]['frames']['hd']
    for key in sectors.values():
        for other in sectors.values():
            for part in range(24):
                change(key,other,part*(clips[key]['frames']-1)//23,'hold')
    portraits=read(base/'gallery.json')
    for art in portraits:
        img=QImage(str(base/'portraits'/(art['id']+'.png')))
        assert not img.isNull() and img.width()>0 and art['title'] and art['description']
    results[ident]=dict(orderedPairs=len(clips)**2*5,gazeCases=len(sectors)**2*24,
                        decodedPortraits=len(portraits),mirroredAndNormalMaskFrames=count,probedTracks=len(clips)*2)
    print(ident,results[ident],flush=True)
assert len(probes)==714
with ThreadPoolExecutor(4) as pool:
    list(pool.map(metadata,probes))
output.write_text(json.dumps(results,indent=2),encoding='utf8')
print('All video headers verified')
