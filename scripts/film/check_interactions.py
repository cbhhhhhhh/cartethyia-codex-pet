"""Inspect full length web tracks and compare new joins to the shipped neutral frame."""

import argparse, json, tempfile, zipfile
from pathlib import Path
from audit import read, diff
import numpy as np
import cv2

cv2.setNumThreads(1)


def inspect(path, neutral, frames):
    views, m = read(path, frames)
    jumps = [diff(x, y) for x, y in zip(views, views[1:])]
    top = [diff(x[:65], y[:65]) for x, y in zip(views, views[1:])]
    m.update(
        incoming=diff(neutral, views[0]),
        outgoing=diff(views[-1], neutral),
        median=round(float(np.median(jumps)), 4),
        maxStep=max(jumps),
        largestStep=int(np.argmax(jumps)) + 1,
        headMovement=round(sum(top), 2),
    )
    return m


def main(ready, source, out):
    status = json.loads(out.read_text()) if out.exists() else {}
    with tempfile.TemporaryDirectory() as tmp:
        roles = {}
        for p in sorted(ready.glob("*.mp4")):
            if p.stem in status and status[p.stem].get("stamp") == p.stat().st_mtime_ns:
                continue
            role = p.stem.split("_")[0]
            if role not in roles:
                with zipfile.ZipFile(next(source.glob(role + "-*-web.petpart"))) as z:
                    f = Path(tmp) / "idle.mp4"
                    f.write_bytes(z.read("films/idle.mp4"))
                    stream = cv2.VideoCapture(str(f))
                    n = int(stream.get(cv2.CAP_PROP_FRAME_COUNT))
                    stream.release()
                    roles[role] = read(f, n)[0][0]
            n = p.with_suffix(".mask").stat().st_size // 1152
            record = inspect(p, roles[role], n)
            record["stamp"] = p.stat().st_mtime_ns
            status[p.stem] = record
            print(
                p.stem,
                n,
                record["incoming"],
                record["outgoing"],
                record["maxStep"],
                len(record["duplicateFrames"]),
                len(record["sourceEdgeContact"]),
                flush=True,
            )
            out.write_text(json.dumps(status, indent=2) + "\n")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    for name in ("ready", "source", "out"):
        args.add_argument(name, type=Path)
    main(**vars(args.parse_args()))
