"""Boundaries and cancellation in the installed Windows timeline, with released manifests."""
import json
from pathlib import Path
import sys
install,home,output=[Path(x).resolve() for x in sys.argv[1:4]]
sys.path.insert(0,str(install/"windows"))
from film_timeline import Position,Request,Timeline,distance
tracks=loops=exits=joins=strides=0
for role in (home/"characters").iterdir():
    mark=role/"current.json"
    if not mark.is_file():continue
    ver=json.loads(mark.read_bytes())["version"]
    lib=json.loads((role/"versions"/ver/"pet-plus.json").read_bytes())
    clips=lib["clips"];idle=lib["states"]["idle"]
    fixture=Timeline(clips,idle)
    for key,s in clips.items():
        c=s["film"];tracks+=1
        held=Request(key);fixture.request(held);fixture.present(Position(held,0))
        if "sustain" in c:
            a,b=c["sustain"]
            fixture.present(Position(held,b-1))
            assert fixture.next()==Position(held,a)
            loops+=1
        for a,b in c.get("exits",[]):
            once=Request(key,"once")
            fixture.request(once);fixture.present(Position(once,0));fixture.present(Position(once,a))
            fixture.request(Request(idle))
            assert fixture.next()==Position(once,b)
            exits+=1
        for f,sector,to in c.get("gazeJoins",[]):
            dest=next(k for k,v in clips.items() if v["film"].get("gazeIndex")==sector)
            if abs(sector-c["gazeIndex"]) not in (1,15):continue
            fixture.request(held);fixture.present(Position(held,0));fixture.present(Position(held,f));fixture.request(Request(dest))
            assert fixture.next()==Position(Request(dest),to)
            joins+=1
        if c.get("stride"):
            vals=[distance(c,i) for i in range(s["frames"])]
            assert vals==sorted(vals) and vals[-1]==1 and vals[0]==0
            strides+=1
    names=[k for k,v in clips.items() if not v.get("system")]
    t=Timeline(clips,idle);hold=Request(idle)
    t.present(Position(hold,0));t.request(Request(names[0],"once"));t.request(hold)
    assert not t.leaving and t.next().request==hold
    once=Request(names[0],"once");t.request(once);t.present(Position(once,0))
    t.request(once);assert t.leaving
    t.request(Request(names[1],"once"));t.request(Request(names[2],"once"))
    for _ in range(clips[once.key]["frames"]+2):
        n=t.next();t.present(n)
        if n.request.key==names[2]:break
    assert t.shown.request.key==names[2] and t.shown.frame==0
assert tracks==357 and loops and exits and strides
result=dict(tracks=tracks,sustainBoundaries=loops,matchedExits=exits,directGazeJoins=joins,strideCurves=strides,withdrawnHold=True,oneShotReplay=True,latestRequestWins=True)
output.write_text(json.dumps(result,indent=2),encoding="utf8");print(json.dumps(result))
