"""Audit each packed RGBA frame, timing and neutral seam; render contact sheets from shipping assets."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
from statistics import median
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("cartethyia", "lily", "phrolova", "phoebe", "denia", "shorekeeper", "sigrika")
cv2.setNumThreads(1)


def decoded(path):
    return Image.open(path).convert("RGBA")


def bounds(alpha):
    ys, xs = np.where(alpha > 0)
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)


def feature(frame):
    # Use the subject after compositing on a neutral plate, separately from the transparent edge.
    a = frame[:, :, 3].astype(np.float32) / 255
    px = frame[:, :, :3] * a[:, :, None] + 187 * (1 - a[:, :, None])
    grey = cv2.cvtColor(np.uint8(px), cv2.COLOR_RGB2GRAY)
    lap = np.abs(cv2.Laplacian(grey, cv2.CV_32F, ksize=3))
    interior = cv2.erode((a > 0.8).astype("uint8"), np.ones((3, 3), np.uint8)) != 0
    return round(float(np.percentile(lap[interior], 80)), 2) if interior.any() else 0


def audit(job):
    role, path, name, spec, samples = job
    atlas = decoded(path / spec["file"])
    count = spec["frames"]
    w, h = atlas.width // count, atlas.height
    assert (w, h) == (288, 312) and 5 <= count <= 48, (role, name, atlas.size)
    a = np.asarray(atlas)
    frames = [a[:, i * w : (i + 1) * w, :] for i in range(count)]
    indices = spec["drawnCels"]
    checks = 0
    ink = []
    edge = []
    sigs = []
    bounds_all = []
    assert (
        indices == sorted(set(indices)) and indices[0] == 0 and indices[-1] == count - 1
    ), (role, name, "ink indices")
    assert spec["timeline"][0] == 0 and spec["timeline"][-1] == count - 1, (
        role,
        name,
        "seam ordering",
    )
    assert np.array_equal(frames[0], frames[-1]), (role, name, "neutral seam")
    for f in frames:
        x, y, u, v = bounds(f[:, :, 3])
        bounds_all.append((x, y, u, v))
        assert 0 <= x < u <= w and 0 <= y < v <= h
        assert f[:, :, 3].min() == 0 and f[:, :, 3].max() > 220, (role, name, "matte")
        crop = np.ascontiguousarray(f[y:v, x:u])
        sigs.append(hashlib.blake2s(crop.tobytes()).digest())
    for i in indices:
        ink.append(feature(frames[i]))
        x, y, u, v = bounds_all[i]
        if x <= 1 or y <= 1 or u >= w - 1 or v >= h - 1:
            edge.append(i)
    for left, right in zip(indices, indices[1:]):
        assert right - left in (1, 3), (role, name, "unexpected transition")
        for i in range(left + 1, right):
            parent = left if i == left + 1 else right
            # Production uses lossless cels. A registration cel must be an exact integer translation.
            p, q = bounds_all[i], bounds_all[parent]
            assert (
                max(abs(p[k] - q[k]) for k in range(4)) <= 2 and sigs[i] == sigs[parent]
            ), (role, name, i, "altered face/body pixels")
            checks += 1
    unique = len(set(sigs[i] for i in indices))
    duration = len(spec["timeline"]) / spec["fps"]
    assert unique >= 5 and 2.4 <= duration <= 8.6, (role, name, unique, duration)
    assert min(ink) > 3, (role, name, "missing ink")
    rest = hashlib.sha256(frames[0].tobytes()).hexdigest()
    path_part = Path(spec["file"]).stem
    if samples:
        cells = [
            indices[round(t * (len(indices) - 1))] for t in (0.16, 0.38, 0.56, 0.78)
        ]
        tiny = Image.new("RGB", (72 * 4, 78), "#f6f4f1")
        for j, i in enumerate(cells):
            im = Image.fromarray(frames[i])
            im.thumbnail((72, 78), Image.Resampling.LANCZOS)
            tiny.paste(im, (j * 72, 0), im)
        thumb = samples / (path_part + ".jpg")
        thumb.parent.mkdir(parents=True, exist_ok=True)
        tiny.save(thumb, quality=83)
    return dict(
        title=name,
        seconds=duration,
        atlasFrames=count,
        inkCels=len(indices),
        uniqueInk=unique,
        registeredFramesChecked=checks,
        sharpnessMin=min(ink),
        sharpnessMedian=round(median(ink), 2),
        edgeFrames=edge,
        neutral=rest,
        digest=hashlib.sha256((path / spec["file"]).read_bytes()).hexdigest(),
    )


def sheets(dir, items, specs):
    fontfile = Path("/System/Library/Fonts/Hiragino Sans GB.ttc")
    font = (
        ImageFont.truetype(str(fontfile), 15)
        if fontfile.exists()
        else ImageFont.load_default()
    )
    for page in range((len(items) + 11) // 12):
        group = items[page * 12 : page * 12 + 12]
        board = Image.new("RGB", (3 * 306, 4 * 110), "#f6f4f1")
        pen = ImageDraw.Draw(board)
        for i, title in enumerate(group):
            im = Image.open(dir / (Path(specs[title]["file"]).stem + ".jpg"))
            x = i % 3 * 306
            y = i // 3 * 110
            board.paste(im, (x, y))
            pen.text((x + 3, y + 81), title, font=font, fill="#332e38")
        board.save(dir.parent / f"{dir.name}-{page:02}.jpg", quality=88)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--proof", type=Path)
    ap.add_argument("--stage", type=Path)
    ap.add_argument("roles", nargs="*", default=ROLES)
    args = ap.parse_args()
    summary = {}
    for role in args.roles:
        path = (
            args.stage / role
            if args.stage
            else ROOT / ("art/pets" if role in ROLES[:2] else "characters/packs") / role
        )
        data = json.loads((path / "pet-plus.json").read_text())["clips"]
        spec = json.loads((path / "repertoire.json").read_text())
        titles = [e["title"] for e in spec]
        pics = json.loads((path / "gallery.json").read_text())
        assert set(titles) == set(data)
        proof = args.proof / role if args.proof else None
        with ProcessPoolExecutor(max_workers=4) as pool:
            results = list(
                pool.map(
                    audit,
                    [(role, path, t, data[t], proof) for t in titles],
                    chunksize=3,
                )
            )
        assert len({a["digest"] for a in results}) == len(data)
        assert len({a["neutral"] for a in results}) == 1
        assert not any(a["edgeFrames"] for a in results), (
            role,
            "drawn cel touches atlas margin",
        )
        atlas = decoded(path / "spritesheet.webp")
        assert atlas.size == (1536, 2288)
        directions = []
        for row, n in enumerate([6, 8, 8, 4, 5, 8, 6, 6, 6, 8, 8]):
            row_hashes = []
            for i in range(n):
                im = decoded(path / "display" / f"{row}-{i}.webp")
                assert (
                    im.getchannel("A").getextrema()[0] == 0
                    and im.getchannel("A").getextrema()[1] > 220
                )
                base_cell = atlas.crop(
                    (192 * i, 208 * row, 192 * (i + 1), 208 * (row + 1))
                )
                assert (
                    base_cell.tobytes()
                    == im.resize((192, 208), Image.Resampling.LANCZOS).tobytes()
                ), (role, row, i, "base and Retina differ")
                row_hashes.append(hashlib.sha256(im.tobytes()).digest())
            assert len(set(row_hashes)) == n, (role, row, "duplicate base drawing")
            if row >= 9:
                directions.extend(row_hashes)
        assert len(set(directions)) == 16, (role, "duplicate gaze")
        portraits = []
        for item in pics:
            picture = decoded(path / "portraits" / (item["id"] + ".png"))
            assert min(picture.size) >= 160 and picture.getchannel("A").getbbox(), (
                role,
                item["id"],
                "missing portrait",
            )
            portraits.append(hashlib.sha256(picture.tobytes()).digest())
        assert len(set(portraits)) == len(pics), (
            role,
            "duplicate dialogue illustration",
        )
        if proof:
            sheets(proof, titles, data)
            (proof.parent / (role + "-frames.json")).write_text(
                json.dumps(results, ensure_ascii=False, indent=2) + "\n"
            )
        summary[role] = dict(
            actions=len(titles),
            portraits=len(pics),
            baseAnimations=9,
            gazeDirections=16,
            atlasFrames=sum(a["atlasFrames"] for a in results),
            paintedCels=sum(a["inkCels"] for a in results),
            registeredFramesVerified=sum(a["registeredFramesChecked"] for a in results),
            minDistinctPaintedCels=min(a["uniqueInk"] for a in results),
            secondsRange=[
                min(a["seconds"] for a in results),
                max(a["seconds"] for a in results),
            ],
            commonNeutralExact=True,
            clipsAtMargin=sum(bool(a["edgeFrames"]) for a in results),
        )
        print(role, summary[role], flush=True)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
