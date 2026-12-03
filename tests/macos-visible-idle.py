"""Measure only a verified on-screen, idle app and its broker in a disposable profile."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
QUERY = """
import CoreGraphics
import Foundation
let pid = Int(CommandLine.arguments[1])!
let windows = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
let count = windows.filter { entry in
    guard (entry[kCGWindowOwnerPID as String] as? Int) == pid,
          let bounds = entry[kCGWindowBounds as String] as? NSDictionary,
          let box = CGRect(dictionaryRepresentation: bounds),
          let alpha = entry[kCGWindowAlpha as String] as? Double else { return false }
    return alpha > 0 && box.width >= 100 && box.height >= 108 && box.width < 350 && box.height < 380
}.count
print(count)
"""


def cpu_seconds(display):
    total = 0.0
    for part in display.split(":"):
        total = total * 60 + float(part)
    return total


def sample(gui, reader):
    rows = {}
    for line in subprocess.check_output(
        ["ps", "-axo", "pid=,ppid=,time=,rss=,comm="], text=True
    ).splitlines():
        pid, parent, cpu, rss, name = line.strip().split(None, 4)
        if int(pid) == gui or (int(parent) == gui and "ython" in name):
            rows[int(pid)] = (cpu_seconds(cpu), int(rss))
    if len(rows) != 2:
        return None
    visible = int(subprocess.check_output([reader, str(gui)], text=True))
    return (
        sorted(rows),
        sum(v[0] for v in rows.values()),
        round(sum(v[1] for v in rows.values()) / 1024, 2),
        visible,
    )


def main(app, output, seconds=150):
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="petvis-") as td:
        tmp = Path(td)
        source = tmp / "windows.swift"
        source.write_text(QUERY)
        reader = tmp / "windows"
        subprocess.run(["swiftc", "-O", str(source), "-o", str(reader)], check=True)
        store = tmp / "pet"
        profile = store / "profiles/main"
        profile.mkdir(parents=True)
        (store / "onboarding-v3.json").write_text("{}")
        cfg = json.loads((ROOT / "examples/config.json").read_text())
        cfg.update(
            pack="cartethyia",
            placement="desktop",
            randomActions=False,
            whispers=False,
            notifications=False,
            chat=False,
            chatSource="off",
            x=75,
            y=130,
            size=128,
            characterSchema=1,
        )
        (profile / "config.json").write_text(json.dumps(cfg))
        env = dict(os.environ, PET_PLUS_HOME=str(store), CODEX_HOME=str(tmp / "codex"))
        os.makedirs(env["CODEX_HOME"])
        subprocess.run(
            [app / "Contents/Resources/configure-app.sh", "--runtime"],
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        gui = subprocess.Popen(
            [app / "Contents/MacOS/Companion", "--background", "--api"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            started = time.monotonic()

            def observe():
                group = sample(gui.pid, reader)
                status = profile / "status.json"
                idle = (
                    status.is_file()
                    and json.loads(status.read_text()).get("state") == "idle"
                )
                return group if group and group[-1] > 0 and idle else None

            while not observe():
                if time.monotonic() - started > 22:
                    raise RuntimeError(
                        "WindowServer or idle event state missing for the QA process"
                    )
                time.sleep(0.3)
            time.sleep(5)
            start = time.monotonic()
            initial = observe()
            records = []
            deadline=start+seconds
            output.parent.mkdir(parents=True, exist_ok=True)
            while time.monotonic()<deadline:
                time.sleep(max(0,min(30,deadline-time.monotonic())))
                group = observe()
                assert (
                    group and initial[0] == group[0]
                ), "visible idle GUI/broker changed"
                records.append(
                    {
                        "seconds": round(time.monotonic() - start, 3),
                        "cpu_seconds": round(group[1] - initial[1], 3),
                        "rss_MiB": group[2],
                        "visible_pet_windows": group[3],
                    }
                )
                output.with_suffix(".partial").write_text(json.dumps(records,indent=2)+"\n")
            last = records[-1]
            average = round(100 * last["cpu_seconds"] / last["seconds"], 3)
            result = {
                "observed_seconds": last["seconds"],
                "average_gui_and_broker_cpu_percent": average,
                "max_combined_rss_MiB": max(x["rss_MiB"] for x in records),
                "intervals": records,
            }
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(result, indent=2) + "\n")
            output.with_suffix(".partial").unlink(missing_ok=True)
            print(json.dumps({k:v for k,v in result.items() if k!="intervals"}))
            assert (
                average < 2 and result["max_combined_rss_MiB"] < 200
            ), "visible idle performance budget"
        finally:
            gui.terminate()
            gui.wait(timeout=12)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds",type=int,default=150)
    args = parser.parse_args()
    if args.seconds<30:
        parser.error("Measure for at least 30 seconds")
    main(args.app.resolve(), args.output, args.seconds)
