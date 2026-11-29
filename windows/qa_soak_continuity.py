"""Verify a continuous hour when two qa_soak observers sampled the same installed PID.

The first observer has already stopped. The second one's JSONL remains append-only.
On Windows x64 the NTFS creation time of each newly opened JSONL anchors that
observer's monotonic offsets. Validate the inter-sample gaps and the original
official probe times before combining any evidence.
"""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time
import psutil

parser = argparse.ArgumentParser()
parser.add_argument("pid", type=int)
parser.add_argument("installer", type=Path)
parser.add_argument("first", type=Path)
parser.add_argument("continuing", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
assert sys.platform == "win32"
assert args.output.resolve() not in (args.first.resolve(), args.continuing.resolve())
args.output.mkdir(parents=True, exist_ok=True)
target = psutil.Process(args.pid)
born = target.create_time()
binary = Path(target.exe())
assert binary.name.lower() == "pythonw.exe" and (binary.parent.parent / "Cartethyia.exe").is_file()
assert "app.py" in [Path(arg).name for arg in target.cmdline()]


def sha(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def timestamp(value):
    return dt.datetime.fromtimestamp(value).astimezone().isoformat(timespec="milliseconds")


def stamp(path):
    return path.stat().st_birthtime


def rows(path):
    # A concurrent writer might be in the process of appending its last line.
    data = path.read_bytes().splitlines(keepends=True)
    return [json.loads(line) for line in data if line.endswith(b"\n")]


def check_identity():
    assert target.is_running() and target.create_time() == born and Path(target.exe()) == binary


def write(name, data):
    (args.output / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")


original = args.first / "soak-samples.jsonl"
live = args.continuing / "soak-samples.jsonl"
first_origin, live_origin = stamp(original), stamp(live)
old_rows = rows(original)
assert old_rows and abs(original.stat().st_mtime - (first_origin + old_rows[-1]["elapsed"])) < .5
assert born <= first_origin < live_origin
all_sources = (original, live)
digest = sha(args.installer)
assert (args.installer.parent / "SHA256SUMS-Windows.txt").read_text().split() == [digest,args.installer.name]
probes = json.loads((args.first / "probes.json").read_bytes())
assert all(p["ok"] and abs(p["elapsed_s"] - p["minute"]*60) < 2 for p in probes)
assert [p["minute"] for p in probes] == [0,15]
join_gap = live_origin + rows(live)[0]["elapsed"] - first_origin - old_rows[-1]["elapsed"]
assert 0 < join_gap <= 31, "The observers missed a sampling interval"
clock_elapsed = time.time() - first_origin
qpc_start = time.monotonic() - clock_elapsed
assert clock_elapsed < 30*60, "No time left to collect the original 30-minute probe"
write("identity.json", dict(pid=target.pid, created=timestamp(born), installer_sha256=digest,
                            original=timestamp(first_origin), continuation=timestamp(live_origin),
                            transition_gap_s=round(join_gap,3)))


def probe(minute):
    check_identity()
    at = time.monotonic()
    elapsed = at - qpc_start
    assert abs(elapsed - minute*60) <= 2
    cmd = [sys.executable, "-X", "utf8", "-B", str(Path(__file__).with_name("qa_probe.py")),
           str(binary.parent.parent)]
    answer = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=125,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    probes.append(dict(minute=minute, elapsed_s=round(elapsed,2),
                       latency_s=round(time.monotonic()-at,2), ok=answer.returncode==0))
    write("probes.json", probes)
    assert answer.returncode == 0, "The real Codex arithmetic probe failed"


def wait_until(monotonic_time):
    while time.monotonic() < monotonic_time:
        check_identity()
        time.sleep(min(2, max(0, monotonic_time - time.monotonic())))


for minute in (30,45,60):
    wait_until(qpc_start + minute*60)
    probe(minute)
check_identity()
deadline = time.monotonic() + 35
while live_origin + rows(live)[-1]["elapsed"] < first_origin + 3600:
    assert time.monotonic() < deadline, "Live observer stopped sampling"
    wait_until(time.monotonic()+.25)
combined = []
for path in all_sources:
    offset = stamp(path) - first_origin
    for sample in rows(path):
        check_identity()
        assert sample["pid"]==args.pid
        sample["elapsed"] = round(sample["elapsed"] + offset, 3)
        combined.append(sample)
        if combined[-1]["elapsed"] >= 3600:
            break
intervals = [b["elapsed"]-a["elapsed"] for a,b in zip(combined, combined[1:])]
assert min(intervals)>0 and max(intervals)<=31 and len(combined)>=121
assert all(b["cpu_seconds"]>=a["cpu_seconds"] for a,b in zip(combined,combined[1:]))
with (args.output/"soak-samples.jsonl").open("w",encoding="utf8") as dest:
    for sample in combined:
        dest.write(json.dumps(sample) + "\n")
duration = combined[-1]["elapsed"] - combined[0]["elapsed"]
assert duration>=3600 and digest==sha(args.installer)
rates=[(b["cpu_seconds"]-a["cpu_seconds"])*100 / gap for a,b,gap in zip(combined,combined[1:],intervals)]
idle=[rate for rate,a,b in zip(rates,combined,combined[1:]) if a["state"]==b["state"]=="idle"]
rss=[s["rss_mib"] for s in combined]
summary=dict(start=timestamp(first_origin + combined[0]["elapsed"]),end=timestamp(first_origin + combined[-1]["elapsed"]),
             pid=target.pid,created=timestamp(born),gui_image="runtime/pythonw.exe",gui_sha256=sha(binary),
             installer_sha256=digest,monitored_seconds=round(duration,3),samples=len(combined),exceptions=[],
             gui_cpu_percent_one_core=round((combined[-1]["cpu_seconds"]-combined[0]["cpu_seconds"])*100/duration,3),
             gui_cpu_interval_peak_percent=round(max(rates),3),idle_intervals=len(idle),
             idle_cpu_percent=round(statistics.mean(idle),3) if idle else None,gui_rss_peak_mib=max(rss),
             gui_rss_median_mib=statistics.median(rss),gui_rss_initial_mib=rss[0],gui_rss_final_mib=rss[-1],
             gui_rss_change_mib=round(rss[-1]-rss[0],2),
             process_tree_rss_sampled_peak_mib=max(s["rss_mib"]+sum(c["rss_mib"] for c in s["children"]) for s in combined),
             locked_samples=sum(s["desktop_locked"] for s in combined),probes=probes,
             observer_segments=[dict(start=timestamp(first_origin),samples=len(old_rows)),
                                dict(start=timestamp(live_origin),samples=len(combined)-len(old_rows))],
             largest_sample_gap_s=round(max(intervals),3),transition_gap_s=round(join_gap,3))
write("soak-summary.json", summary)
print(json.dumps(summary), flush=True)
