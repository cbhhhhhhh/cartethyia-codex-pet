"""Audit the shipped tracks, including joins that only happen while interactive."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess as sp
import sys

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import characters


def diff(a, b):
    return round(float(cv2.absdiff(a, b).mean()), 4)


def read(path, frames):
    capture = cv2.VideoCapture(str(path))
    images = []
    ext = []
    feet = []
    duplicates = []
    previous = None
    assert capture.get(cv2.CAP_PROP_FPS) == 24
    while True:
        valid, packed = capture.read()
        if not valid:
            break
        assert packed.shape == (1280, 640, 3)
        color, mask = np.split(packed, 2)
        alpha = mask[:, :, 1]
        assert alpha.max() >= 250 and alpha.min() <= 2
        pos = len(images)
        if previous is not None and np.array_equal(previous, packed):
            duplicates.append(pos)
        previous = packed
        # Ignore detached motes for foot and body bounds. Report the largest
        # connected opaque region separately from the outer visible effects.
        _, _, stats, _ = cv2.connectedComponentsWithStats(np.uint8(alpha > 100))
        x, y, w, h, n = stats[1 + np.argmax(stats[1:, 4])]
        assert n > 12000
        feet.append(int(y + h))
        ext.append((x, y, x + w, y + h))
        visible = color.astype(np.int16) + (255 - alpha[:, :, None].astype(np.int16)) * 85 // 255
        images.append(
            cv2.resize(
                np.clip(visible, 0, 255).astype(np.uint8), (128, 128), interpolation=cv2.INTER_AREA
            )
        )
    assert len(images) == frames
    rect = [int(v) for v in [*np.min(ext, 0)[:2], *np.max(ext, 0)[2:]]]
    # The desktop now reserves the whole square. Track contact with the
    # source edges separately so a departing particle can be reviewed.
    contacts = [i for i, (x, y, r, b) in enumerate(ext) if x <= 1 or y <= 1 or r >= 639 or b >= 639]
    return images, dict(
        frames=frames,
        duplicateFrames=duplicates,
        bodyBox=rect,
        footRange=[min(feet), max(feet)],
        sourceEdgeContact=contacts,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("pack", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--web", type=Path)
    p.add_argument("--hd", type=Path)
    p.add_argument("--decoder", type=Path)
    a = p.parse_args()
    characters.validate(a.pack)
    info = characters.read(a.pack / "pet-plus.json")
    result = {}
    edges = {}
    hashes = set()
    for name, spec in info["clips"].items():
        cut = spec["film"]
        key = cut["id"]
        path = (a.web or a.pack) / spec["file"]
        h = sha256(path.read_bytes()).hexdigest()
        assert h not in hashes
        hashes.add(h)
        if a.decoder:
            for track in ["master", "native"]:
                sp.run(
                    [
                        a.decoder,
                        "decode",
                        ((a.hd or a.pack) if track == "master" else a.pack) / cut[track],
                        "--check",
                    ],
                    check=True,
                )
        f, m = read(path, spec["frames"])
        edges[key] = (f[0], f[-1])
        differences = [diff(x, y) for x, y in zip(f, f[1:])]
        m.update(
            title=name,
            seconds=round(len(f) / 24, 3),
            median=float(np.median(differences)),
            p95=round(float(np.percentile(differences, 95)), 4),
            maximum=max(differences),
            largestStep=int(np.argmax(differences)) + 1,
            firstLast=diff(f[-1], f[0]),
        )
        if cut.get("sustain"):
            l, r = cut["sustain"]
            m["loop"] = dict(first=l, endExclusive=r, join=diff(f[r - 1], f[l]))
        m["exits"] = [[x, y, diff(f[x], f[y])] for x, y in cut.get("exits", [])]
        result[key] = m
        print(key, m["bodyBox"], len(m["sourceEdgeContact"]), m.get("loop"), flush=True)
    cross = [
        (diff(end, start), k, j) for k, (_, end) in edges.items() for j, (start, _) in edges.items()
    ]
    report = dict(
        canvas=[2048, 2048],
        fps=24,
        uniqueMovies=len(hashes),
        frames=sum(x["frames"] for x in result.values()),
        directedJoins=len(cross),
        worstJoin=max(cross),
        clips=result,
    )
    a.out.parent.mkdir(exist_ok=True, parents=True)
    a.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
