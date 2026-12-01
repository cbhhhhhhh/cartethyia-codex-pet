"""Verify real macOS fullscreen Space transitions. Exit 77 while the interactive desktop is locked."""
import argparse
import json
import os
from pathlib import Path
import plistlib
import subprocess
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--binary",type=Path,default=Path.home()/"Applications/Codex Pet Plus.app/Contents/MacOS/Companion")
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
def write(data):
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(data,indent=2)+"\n")
# A regular AppKit application cannot take keyboard focus or enter a user Space behind the lock screen.
ioreg=plistlib.loads(subprocess.check_output(["ioreg","-n","Root","-d1","-a"]))
info=ioreg[0] if isinstance(ioreg,list) else ioreg
sessions=info.get("IOConsoleUsers",[])
if info.get("IOConsoleLocked") or any(s.get("kCGSSessionOnConsoleKey") and s.get("CGSSessionScreenIsLocked") for s in sessions):
    write({"result":"requires-unlocked-desktop","observations":[]})
    raise SystemExit(77)
with tempfile.TemporaryDirectory(dir="/tmp",prefix="pet-space-") as temp:
    tmp=Path(temp); check=tmp/"SpaceCheck.app"; contents=check/"Contents"; bin=contents/"MacOS"
    bin.mkdir(parents=True)
    (contents/"Info.plist").write_bytes(plistlib.dumps(dict(CFBundleIdentifier="local.cartethyia.spacetest",CFBundleExecutable="SpaceCheck",CFBundlePackageType="APPL")))
    subprocess.run(["swiftc",ROOT/"tests/macos-fullscreen.swift","-o",bin/"SpaceCheck"],check=True)
    subprocess.run(["codesign","--force","--sign","-",check],check=True,capture_output=True)
    data=tmp/"support"; p=data/"profiles/space"; p.mkdir(parents=True); codex=tmp/"codex"; codex.mkdir()
    cfg=json.loads((ROOT/"examples/config.json").read_text())
    cfg.update(hideFullscreen=True,placement="desktop",randomActions=False,notifications=False,whispers=False)
    (p/"config.json").write_text(json.dumps(cfg))
    env={**os.environ,"PET_PLUS_HOME":str(data),"CODEX_HOME":str(codex)}
    proc=subprocess.Popen([args.binary,"--profile","space"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        time.sleep(2)
        result=tmp/"result.json"
        subprocess.run(["open","-n","-W","-a",check,"--args",str(proc.pid),result],check=True,timeout=25)
        observed=json.loads(result.read_text())
        passed=(all(s["frontmost"] and not s["sessionLocked"] for s in observed)
                and [s["fullScreenStyle"] for s in observed]==[False,True,False]
                and [s["petWindows"] for s in observed]==[1,0,1])
        write({"result":"passed" if passed else "unverified","observations":observed})
        if not passed: raise SystemExit(1)
    finally:
        proc.terminate(); proc.wait(timeout=10)
