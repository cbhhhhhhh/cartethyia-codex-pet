"""Compare the installed Qt JS engine's articulated poses with frozen Mac reference samples."""
import json,sys
from pathlib import Path
install,home,output=[Path(v).resolve() for v in sys.argv[1:4]]
sys.path[:0]=[str(install/"windows"),str(install/"src")]
from PySide6.QtWidgets import QApplication
from rig import Rig
app=QApplication([])
reference=json.loads((Path(__file__).resolve().parents[1]/"docs/qa/0.3.2/parity.json").read_bytes())
results=[]
for role,fixture in reference["roles"].items():
    slot=home/"characters"/role
    ver=json.loads((slot/"current.json").read_bytes())["version"]
    classic=slot/"versions"/ver/"classic"
    rig=Rig(classic)
    cues=list(fixture["cues"]);total=0;worst=0.
    for sample in fixture["samples"]:
        t=sample["t"]
        while cues and cues[0][0]<=t+.00006:
            start,key,loop,gaze=cues.pop(0)
            args=(key,loop,start,-1 if gaze is None else gaze)
            rig.cue.call([rig.engine.toScriptValue(v) for v in args])
        vals=rig.layers.call([rig.engine.toScriptValue(t)]).toVariant()
        seen={v["key"]:[v[k] for k in ("x","y","a","w","h","show","cel")] for v in vals if v["show"]>=.001}
        expected=sample["layers"]
        assert seen.keys()==expected.keys(),(role,t,set(seen)^set(expected))
        for key,parts in expected.items():
            worst=max(worst,*(abs(a-b) for a,b in zip(seen[key],parts)))
        total+=len(seen)
    assert worst<=.002,(role,worst)
    results.append(dict(role=role,poses=len(fixture["samples"]),visibleLayers=total,maxError=round(worst,6),actions=len(rig.meta["actions"])))
output.write_text(json.dumps(results,indent=2),encoding="utf8");print(json.dumps(results))
