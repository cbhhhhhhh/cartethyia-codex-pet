"""Temporarily select actual Windows display scales on the unlocked monitor, then restore its original scale."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from pywinauto import Desktop
from qa_session import desktop_status

parser = argparse.ArgumentParser()
parser.add_argument("install", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--settings", action="store_true",help="Capture all nine settings states at native 100% and 150%")
args = parser.parse_args()
assert not desktop_status()["locked"]
args.output.mkdir(parents=True, exist_ok=True)
desktop = Desktop(backend="uia")
def wait(predicate, timeout=12):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(.15)
    raise TimeoutError("Windows display scaling control did not respond")

def control():
    for window in desktop.windows():
        if window.window_text() in ("设置", "Settings"):
            for box in window.descendants(control_type="ComboBox"):
                if box.element_info.automation_id == "SystemSettings_Display_Scaling_ItemSizeOverride_ComboBox":
                    return box
    return None

def selection():
    box = control()
    if box:
        for child in box.children():
            match = re.search(r"(\d+)\s*%", child.window_text())
            if match:
                return int(match[1])

def choose(number):
    if selection() == number:
        return
    assert not desktop_status()["locked"]
    box = wait(control)
    box.expand()
    def option():
        for window in desktop.windows():
            if window.window_text() in ("设置", "Settings") or window.process_id() == box.process_id():
                for choice in window.descendants(control_type="ListItem"):
                    if re.match(rf"^{number}\s*%", choice.window_text()):
                        return choice
        return None
    item = wait(option, 4)
    item.select()
    wait(lambda: selection() == number)
    time.sleep(.6)

os.startfile("ms-settings:display")
original = wait(selection)
runtime = args.install.resolve() / "runtime/python.exe"
child = Path(__file__).with_name("qa_scale.py")
env = dict(os.environ)
env.pop("QT_SCALE_FACTOR", None)
measures = {}
try:
    for number in ((100,150) if args.settings else (100,125,150,200)):
        choose(number)
        out = args.output / f"{number}.json"
        subprocess.run([runtime, "-X", "utf8", "-B", child, "--child", str(number / 100), out, "--native"],
                       env=env, check=True, timeout=20)
        measures[str(number)] = json.loads(out.read_bytes())
        if args.settings:
            page_dir=args.output/str(number)
            subprocess.run([runtime,"-X","utf8","-B",str(Path(__file__).with_name("qa_settings030.py")),
                str(args.install.resolve()),str(page_dir.resolve()),"--screens",str(number)],env=env,check=True,timeout=90)
            assert len(list(page_dir.glob("*.png")))==9
finally:
    choose(original)
    assert selection() == original
    print("Restored Windows display scale", original, flush=True)
report = dict(original_percent=original, restored_percent=selection(), physical_display=True,
              unlocked=not desktop_status()["locked"], measurements=measures)
assert report["unlocked"]
(args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
