"""Use the project's isolated Chrome fixture with the actual movie pack."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

root=Path(__file__).resolve().parents[2]
sys.path.insert(0,os.environ.get("PET_TEST_RESOURCES",str(root/"src")))
import local_api

role=Path(sys.argv[1]).resolve()
info=json.loads((role/"character.json").read_text(encoding="utf8"))
book=json.loads((role/"pet-plus.json").read_text(encoding="utf8"))
looks={spec["film"]["gazeIndex"]:key for key,spec in book["clips"].items() if "gazeIndex" in spec.get("film",{})}
local_api.role_root=lambda name: role
with tempfile.TemporaryDirectory() as d:
    os.environ["PET_PLUS_HOME"]=d
    folder=Path(d)/"profiles/qa"
    folder.mkdir(parents=True)
    state=dict(pack=info["id"],roleToken="fixture",characterName=info["name"],state="idle",action="idle",bubble="",
               filmAction=book["states"]["idle"],filmRate=0,gazeIndex=-1,clipStart=0)
    def receive(message):
        cmd=message["op"]
        if cmd=="play":
            state.update(filmAction=message["action"].removeprefix("clip:"),filmRate=1,clipStart=int(time.time()*1000))
        if cmd=="sleep":
            state.update(gazeIndex=4)
        if cmd=="wake":
            state.update(filmAction=looks.get(4,state["filmAction"]),gazeIndex=-1,filmFlip=True,clipStart=int(time.time()*1000))
    stage=local_api.LocalStage(folder,receive,lambda:state.copy())
    try:
        result=subprocess.run(["node",root/"tests/browser.mjs",stage.credentials,"film"],capture_output=True,text=True,timeout=50)
        if result.returncode:
            raise RuntimeError(result.stderr[-900:])
        checks=json.loads(result.stdout)
        print(json.dumps(checks,indent=2))
        assert all(checks.values())
    finally:
        stage.close()
