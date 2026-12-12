"""Observe the actual installed app. No task IDs, commands, paths or personal data are reported."""

import argparse
import datetime
import json
import plistlib
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

PROBE = """
import Foundation
import CoreGraphics
let pid = Int(CommandLine.arguments[1])!
let user = CGSessionCopyCurrentDictionary() as? [String:Any] ?? [:]
let locked = user["CGSSessionScreenIsLocked"] as? Bool ?? false
let rows = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]] ?? []
let lit=CGDisplayIsAsleep(CGMainDisplayID()) == 0
let on = rows.contains{ row in
  guard (row[kCGWindowOwnerPID as String] as? Int) == pid,let bounds = row[kCGWindowBounds as String] as? NSDictionary,let b=CGRect(dictionaryRepresentation:bounds) else {return false}
  return b.width>=88 && b.height>=88 && b.width<460 && b.height<500
}
print(locked ? "locked":(!lit ? "asleep":(on ? "visible":"hidden")))
"""


def cpu(value):
    t = 0.0
    for x in value.split(":"):
        t = t * 60 + float(x)
    return t


def processes(binary, broker):
    rows = [
        line.strip().split(None, 4)
        for line in subprocess.check_output(
            ["ps", "-axo", "pid=,ppid=,rss=,time=,comm="], text=True
        ).splitlines()
    ]
    gui = [x for x in rows if len(x) == 5 and x[4] == binary]
    assert len(gui) == 1, "The daily instance could not be identified unambiguously"
    workers = [x for x in rows if len(x) == 5 and x[1] == gui[0][0] and "ython" in x[4]]
    if broker is None:
        ids = [
            p[0]
            for p in workers
            if "broker.py" in subprocess.check_output(["ps", "-p", p[0], "-o", "args="], text=True)
        ]
        if not ids:
            return None
        broker = ids[0]
    primary = next((p for p in workers if p[0] == broker), None)
    assert primary, "broker changed"
    return gui[0], primary, sum(int(p[2]) for p in workers if p != primary)


def stamp():
    tz = datetime.timezone(datetime.timedelta(hours=8))
    return datetime.datetime.now(tz).isoformat(timespec="seconds")


def main(app, out, seconds, version, support):
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    assert info["CFBundleShortVersionString"] == version
    file = support / "profiles/main/status.json"
    binary = str(app / "Contents/MacOS/Companion")
    with tempfile.TemporaryDirectory() as tmp:
        swift = Path(tmp) / "check.swift"
        swift.write_text(PROBE)
        check = swift.with_suffix("")
        subprocess.run(["swiftc", swift, "-o", check], check=True)
        samples = []
        ids = None
        out.parent.mkdir(exist_ok=True, parents=True)
        start = time.monotonic()
        data = dict(started=stamp(), durationTarget=seconds, version=version, samples=samples)
        while True:
            result = processes(binary, ids[1] if ids else None)
            if not result and time.monotonic() - start < 10:
                time.sleep(0.2)
                continue
            gui, broker, extra = result
            if ids is None:
                ids = gui[0], broker[0]
                start = time.monotonic()
                initial = cpu(gui[3]) + cpu(broker[3])
            assert (gui[0], broker[0]) == ids
            elapsed = time.monotonic() - start
            status = json.loads(file.read_bytes()).get("state", "unavailable")
            if status not in (
                "idle",
                "working",
                "thinking",
                "review",
                "waiting-for-approval",
                "success",
                "error",
                "timeout",
            ):
                status = "other"
            visibility = subprocess.check_output([check, gui[0]], text=True).strip()
            # Some macOS sessions return no lock flag from CGSession. Do not log IORegistry contents.
            if b'CGSSessionScreenIsLocked"=Yes' in subprocess.check_output(
                ["/usr/sbin/ioreg", "-n", "Root", "-d1"]
            ):
                visibility = "locked"
            sample = dict(
                s=round(elapsed, 3),
                rssMiB=round((int(gui[2]) + int(broker[2])) / 1024, 2),
                cpuSeconds=round(cpu(gui[3]) + cpu(broker[3]) - initial, 3),
                extraMiB=round(extra / 1024, 2),
                window=visibility,
                state=status,
            )
            if len(samples) % 12 == 0:
                probe = time.monotonic()
                subprocess.run(["codex", "--version"], capture_output=True, timeout=8, check=True)
                sample["cliVersionMs"] = round((time.monotonic() - probe) * 1000, 1)
            samples.append(sample)
            data["updated"] = stamp()
            tmpfile = out.with_suffix(".partial")
            tmpfile.write_text(json.dumps(data, indent=2) + "\n")
            if len(samples) % 60 == 1:
                print(data["updated"], sample, flush=True)
            if elapsed >= seconds:
                break
            time.sleep(max(0.05, min(seconds, 10 * len(samples)) - (time.monotonic() - start)))
        rss = [s["rssMiB"] for s in samples]
        pairs = list(zip(samples, samples[1:]))
        intervals = {
            k: round(
                sum(b["s"] - a["s"] for a, b in pairs if a["window"] == k and b["window"] == k), 2
            )
            for k in ["visible", "hidden", "locked", "asleep"]
        }
        idle = [
            (a, b)
            for a, b in pairs
            if a["window"] == b["window"] == "visible"
            and a["state"] == b["state"] == "idle"
            and a["s"] >= 20
            and b["s"] - a["s"] <= 15
        ]
        idleSeconds = sum(b["s"] - a["s"] for a, b in idle)
        result = dict(
            secondsByView=intervals,
            visibleIdleSeconds=round(idleSeconds, 2),
            visibleIdleCPU=round(
                100 * sum(b["cpuSeconds"] - a["cpuSeconds"] for a, b in idle) / idleSeconds, 3
            )
            if idleSeconds
            else None,
            visibleIdleMedianMiB=statistics.median(b["rssMiB"] for _, b in idle) if idle else None,
            visibleIdleMaxMiB=max((b["rssMiB"] for _, b in idle), default=None),
            observedSeconds=sample["s"],
            uninterrupted=True,
            measurements=len(samples),
            cpuPercent=round(sample["cpuSeconds"] * 100 / elapsed, 3),
            peakMiB=max(rss),
            first5minMedianMiB=statistics.median(rss[:30]),
            last5minMedianMiB=statistics.median(rss[-30:]),
            maxSampleGap=round(max(b["s"] - a["s"] for a, b in zip(samples, samples[1:])), 3),
            visible=sum(s["window"] == "visible" for s in samples),
            locked=sum(s["window"] == "locked" for s in samples),
            maxVersionMs=max(s.get("cliVersionMs", 0) for s in samples),
        )
        print(result)
        assert result["maxSampleGap"] < 30
        data["summary"] = result
        out.write_text(json.dumps(data, indent=2) + "\n")
        tmpfile.unlink()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("app", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--seconds", type=int, default=3600)
    ap.add_argument("--version", default="0.4.3")
    ap.add_argument(
        "--support", type=Path, default=Path.home() / "Library/Application Support/CodexPetPlus"
    )
    args = ap.parse_args()
    main(args.app.absolute(), args.output, args.seconds, args.version, args.support)
