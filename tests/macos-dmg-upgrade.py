"""Exercise published 0.2.2 -> 0.3.0 -> restore -> 0.3.0 -> uninstall in a disposable Mac home."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import time

p=argparse.ArgumentParser();p.add_argument("old_app",type=Path);p.add_argument("dmg",type=Path);p.add_argument("report",type=Path)
args=p.parse_args()
results={}
def record(key,ok):
    if not ok:raise AssertionError(key)
    results[key]=True
def exe(app):return app/"Contents/MacOS/Companion"
def version(app):return plistlib.loads((app/"Contents/Info.plist").read_bytes())["CFBundleShortVersionString"]
def wait(cond):
    for _ in range(120):
        if cond():return True
        time.sleep(.10)
    return False
def stop(proc):
    proc.terminate()
    proc.wait(timeout=12)
def run(argv,env=None):
    return subprocess.run(list(map(str,argv)),env=env,check=True,capture_output=True)
def copyapp(src,dst):
    if dst.exists():shutil.rmtree(dst)
    run(["ditto",src,dst])
with tempfile.TemporaryDirectory(dir="/tmp",prefix="cpp3-") as temp:
    td=Path(temp);home=td/"home";mount=td/"mount";mount.mkdir();codex=home/".codex";base=td/"pet";profile=base/"profiles/main"
    codex.mkdir(parents=True); profile.mkdir(parents=True)
    env=dict(os.environ,HOME=str(home),PET_PLUS_HOME=str(base),CODEX_HOME=str(codex))
    current=home/"Applications/Codex Pet Plus.app";current.parent.mkdir()
    config=codex/"config.toml";config.write_text('# upgrade test\n[features]\nplugins = true\n');initial=config.read_bytes()
    unrelated=codex/"pets/custom-pet/pet.json";unrelated.parent.mkdir(parents=True);unrelated.write_text('{"fixture":true}')
    old=json.loads(run(["git","show","v0.2.2:examples/config.json"]).stdout)
    old.update(chat=False,whispers=False,notifications=False,persona="fixture old persona",placement="off",rounds=7)
    raw=json.dumps(old,ensure_ascii=False)
    (profile/"config.json").write_text(raw)
    (profile/"history.json").write_text(json.dumps([dict(user="fixture",assistant="original")]))
    record("starting installed version 0.2.2",version(args.old_app)=="0.2.2")
    copyapp(args.old_app,current)
    proc=subprocess.Popen([str(exe(current)),"--background"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:record("0.2.2 GUI and broker launched",wait(lambda:(base/"events.sock").exists()) and proc.poll() is None)
    finally:stop(proc)
    original_history=json.loads((profile/"history.json").read_text())
    run(["hdiutil","attach","-readonly","-nobrowse","-mountpoint",mount,args.dmg])
    try:
        source=mount/"Codex Pet Plus.app";res=source/"Contents/Resources"
        record("DMG Applications link",os.readlink(mount/"Applications")=="/Applications")
        record("DMG version 0.3.0",version(source)=="0.3.0")
        run(["codesign","--verify","--deep","--strict",source]);record("DMG signature",True)
        for f in res.rglob("*"):
            if f.name.endswith(".gguf") or "llama-server" in f.name:raise AssertionError("inference weights in DMG")
        record("DMG has no local inference engine or weights",True)
        copyapp(source,current);live=current/"Contents/Resources"
        run([live/"configure-app.sh"],env)
        proc=subprocess.Popen([str(exe(current)),"--background"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            new=profile/"characters/cartethyia/history.json"
            record("0.3.0 migrated old records",wait(lambda:new.is_file()) and json.loads(new.read_text())[0]["assistant"]=="original")
            cfg=json.loads((profile/"config.json").read_text());record("legacy local config stayed offline",not cfg["chat"] and cfg["chatSource"]=="off")
            record("user persona, rounds, placement retained",cfg["persona"]=="fixture old persona" and cfg["rounds"]==7 and cfg["placement"]=="off")
        finally:stop(proc)
        copyapp(args.old_app,current)
        shutil.copy2(profile/"config.before-0.3.0.json",profile/"config.json")
        proc=subprocess.Popen([str(exe(current)),"--background"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            time.sleep(1)
            record("rolled back 0.2.2 executable and original history",proc.poll() is None and version(current)=="0.2.2" and json.loads((profile/"history.json").read_text())==original_history)
        finally:stop(proc)
        copyapp(source,current);run([current/"Contents/Resources/configure-app.sh"],env)
        record("registration can repeat", (base/"registered").exists() and "pet-plus@cartethyia-local" in config.read_text())
        record("reinstall preserves original config backup",(base/"backup/config.before").read_bytes()==initial)
        record("uninstaller restricted to temporary home",Path(os.readlink(base/"active-app")).resolve()==current.resolve() and current.resolve().is_relative_to(home.resolve()))
        run(["bash",base/"installer/uninstall.sh","--local-only"],env)
        record("uninstall removed temporary app and support",not current.exists() and not base.exists())
        record("uninstall restored Codex configuration byte-for-byte",config.read_bytes()==initial)
        record("unrelated Codex pet kept",unrelated.read_text()=='{"fixture":true}')
    finally:run(["hdiutil","detach",mount])
args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(results,indent=2)+"\n")
print(len(results),"upgrade checks passed")
