"""Assemble drawn sprite cels. Baking permits camera registration and integer translation only."""

from pathlib import Path
import math
import re
import cv2
import numpy as np
from PIL import Image

SIZE = (288, 312)
FLOOR = 296
cv2.setNumThreads(1)
LANCZOS = Image.Resampling.LANCZOS


def matte(source):
    rgba = np.array(Image.open(source).convert("RGBA"))
    a = rgba[:, :, 3]
    border = np.concatenate((rgba[0], rgba[-1], rgba[:, 0], rgba[:, -1]))
    alpha = a.astype(np.float32)
    color = rgba[:, :, :3]
    paper = (color.min(2) > 180) & (np.ptp(color.astype(np.int16), axis=2) < 35)
    mid_paper = (a > 25) & (a < 205) & paper
    if np.count_nonzero(mid_paper) > 0.045 * max(1, np.count_nonzero(a > 229)):
        # The painter occasionally leaves a translucent, near-white paper texture.
        # Remove the connected exterior, preserving white clothing enclosed by ink.
        bright = (color.min(2) > 240) & (np.ptp(color.astype(np.int16), axis=2) < 13)
        removable = (a < 223) | (paper & (a < 246)) | bright
        _, labels = cv2.connectedComponents(removable.astype(np.uint8), 8)
        exterior_ids = np.unique(
            np.concatenate((labels[0], labels[-1], labels[:, 0], labels[:, -1]))
        )
        exterior = np.isin(labels, exterior_ids[exterior_ids != 0])
        distance = cv2.distanceTransform(exterior.astype(np.uint8), cv2.DIST_L2, 5)
        # Retain one antialiased ink edge. Farther exterior is fully transparent.
        edge = np.clip(1.65 - distance, 0, 1)
        alpha = np.where(
            exterior, alpha * edge, np.clip((alpha - 12) * 255 / 238, 0, 255)
        )
    elif np.percentile(border[:, 3], 55) > 68:
        # Some transparent source pages have a faint off-white paper matte.
        low = np.percentile(border[:, 3], 85)
        if low < 227:
            alpha = (
                (alpha - min(196, low + 14)) * 255 / max(32, 249 - min(196, low + 14))
            )
        else:
            white = (rgba[:, :, :3].min(2) > 231) & (
                rgba[:, :, :3].max(2).astype(int) - rgba[:, :, :3].min(2) < 18
            )
            _, labels = cv2.connectedComponents(white.astype("uint8"), 8)
            edges = np.unique(
                np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]])
            )
            alpha[np.isin(labels, edges[edges != 0])] = 0
    else:
        alpha = (alpha - 12) * 255 / 238
    rgba[:, :, 3] = np.clip(np.rint(alpha), 0, 255).astype("uint8")
    return rgba


def seam(density, ideal, radius):
    lo = max(1, int(ideal - radius))
    hi = min(len(density) - 1, int(ideal + radius) + 1)
    offsets = np.arange(lo, hi) - ideal
    smooth = np.convolve(np.asarray(density, dtype=float), np.ones(3) / 3, "same")
    return lo + int(np.argmin(smooth[lo:hi] + np.abs(offsets) * 0.07))


def components(mask):
    n, lab, stats, centers = cv2.connectedComponentsWithStats(mask.astype("uint8"), 8)
    return lab, stats[1:], centers[1:]


def bounds_of_row(band, count, minimum):
    h, w = band.shape
    _, stats, centers = components(band)
    pitch = w / count
    bodies = sorted(
        (float(cx), x, y, bw, bh, area)
        for (x, y, bw, bh, area), (cx, cy) in zip(stats, centers)
        if area > pitch * h * 0.048 and bh > h * 0.33 and bw > pitch * 0.15
    )
    merged = []
    for body in bodies:
        if merged and abs(body[0] - merged[-1][0]) < pitch * 0.36:
            if body[-1] > merged[-1][-1]:
                merged[-1] = body
        else:
            merged.append(body)
    # Main silhouettes, even when there are fewer columns than the model was asked to draw.
    # A detached prop (e.g. Lily's trellis) can be as tall as a person.
    # Extra components belong to their illustrated cell on the requested grid.
    if minimum <= len(merged) <= count and all(b[3] < 1.42 * pitch for b in merged):
        centers = [item[0] for item in merged]
        if len(centers) == 1:
            return [0, w]
        bounds = [0]
        for left, right in zip(centers, centers[1:]):
            mid = (left + right) / 2
            bounds.append(seam(band.sum(0), mid, (right - left) * 0.39))
        return bounds + [w]
    return (
        [0]
        + [seam(band.sum(0), i * w / count, pitch * 0.35) for i in range(1, count)]
        + [w]
    )


def trim(comp):
    rgba = comp.copy()
    a = rgba[:, :, 3]
    mask = a > 53
    lab, stats, _ = components(mask)
    if not len(stats):
        raise ValueError("empty cel")
    largest = int(np.max(stats[:, 4]))
    keep = np.zeros(len(stats) + 1, np.uint8)
    for i, (x, y, w, h, area) in enumerate(stats, 1):
        edge = (
            x <= 1 or y <= 1 or x + w >= rgba.shape[1] - 1 or y + h >= rgba.shape[0] - 1
        )
        if area >= max(7, largest * 0.00075) and not (
            edge and area < largest * 0.08 and min(w, h) < 9
        ):
            keep[i] = 1
    support = cv2.dilate(keep[lab], np.ones((5, 5), np.uint8))
    rgba[:, :, 3] = a * support
    ys, xs = np.where(rgba[:, :, 3] > 55)
    if len(xs) < 60:
        raise ValueError("cel has no body")
    left = max(0, int(xs.min()) - 2)
    top = max(0, int(ys.min()) - 2)
    right = min(rgba.shape[1], int(xs.max()) + 3)
    bottom = min(rgba.shape[0], int(ys.max()) + 3)
    return Image.fromarray(rgba[top:bottom, left:right])


def rows(path, count, columns, minimum=None):
    pixels = matte(path)
    fg = pixels[:, :, 3] > 69
    h, w = fg.shape
    row_bounds = (
        [0]
        + [seam(fg.sum(1), i * h / count, h / count * 0.36) for i in range(1, count)]
        + [h]
    )
    for y, z in zip(row_bounds, row_bounds[1:]):
        band = fg[y:z]
        bounds = bounds_of_row(band, columns, minimum or columns)
        poses = []
        for x, u in zip(bounds, bounds[1:]):
            try:
                pose = trim(pixels[y:z, x:u])
                if pose.height >= max(30, (z - y) * 0.32):
                    poses.append(pose)
            except ValueError:
                pass
        if len(poses) < (minimum or columns):
            raise ValueError(
                f"{path.name}: {len(poses)} cels in row {len(poses)} (need {minimum or columns})"
            )
        yield poses


def feet(im):
    mask = np.array(im.getchannel("A")) > 70
    ys, xs = np.where(mask)
    floor = int(ys.max())
    toe = xs[ys >= floor - max(3, int((floor - ys.min()) * 0.055))]
    return float(np.median(toe)), float(floor)


def register(im, scale, x=143.5, y=FLOOR):
    # One uniform resize of the complete drawing; the same multiplier applies to both axes.
    im = im.convert("RGBA")
    fx, fy = feet(im)
    scale = min(
        scale,
        (SIZE[0] - 8) / im.width,
        (SIZE[1] - 10) / im.height,
        (x - 3) / max(1, fx),
        (SIZE[0] - x - 3) / max(1, im.width - 1 - fx),
        (y - 3) / max(1, fy),
    )
    w = max(1, round(im.width * scale))
    h = max(1, round(im.height * scale))
    im = im.resize((w, h), LANCZOS)
    canvas = Image.new("RGBA", SIZE)
    canvas.alpha_composite(im, (round(x - fx * scale), round(y - fy * scale)))
    return canvas


def normalize_row(poses, height=252, side_margin=None):
    # All drawings share a camera. In a deep bow, the top of the head actually moves down.
    standing = np.median([poses[0].height, poses[-1].height])
    scale = min(
        height / standing,
        (SIZE[0] - 10) / max(im.width for im in poses),
        (FLOOR - 4) / max(im.height for im in poses),
    )
    if side_margin is not None:
        # Wide props can extend much farther from the toes on one side. Use one
        # lens for this entire performance, including its widest silhouette.
        center = 143.5
        for im in poses:
            toe, floor = feet(im)
            scale = min(
                scale,
                (center - side_margin) / max(1, toe),
                (SIZE[0] - center - side_margin) / max(1, im.width - 1 - toe),
                (FLOOR - side_margin) / max(1, floor),
            )
    return [register(im, scale) for im in poses]


def neutral(path):
    im = Image.open(path).convert("RGBA")
    if im.size == SIZE:
        return im
    return im.resize(SIZE, LANCZOS)


def solid_box(im):
    return im.getchannel("A").point(lambda v: 255 if v > 55 else 0).getbbox()


def sample(plots, n):
    if len(plots) == 1:
        return plots * n
    return [plots[round(i * (len(plots) - 1) / max(1, n - 1))] for i in range(n)]


def center(im):
    a = np.asarray(im.getchannel("A"))
    y, x = np.where((a > 100) & (np.indices(a.shape)[0] < SIZE[1] * 0.73))
    return np.array([np.mean(x), np.mean(y)]) if len(x) else np.zeros(2)


def move(im, offset):
    # Pixel copies only. Never mix, stretch or morph faces, fingers or outlines.
    canvas = Image.new("RGBA", im.size)
    canvas.paste(im, (int(offset[0]), int(offset[1])))
    return canvas


def build_strip(ink, path):
    cels = [ink[0]]
    anchors = [0]
    centers = [center(f) for f in ink]
    for i, (a, b) in enumerate(zip(ink, ink[1:])):
        drift = np.rint(np.clip((centers[i + 1] - centers[i]) * 0.22, -2, 2)).astype(
            int
        )
        if np.any(drift):
            cels.extend([move(a, drift), move(b, -drift)])
        cels.append(b)
        anchors.append(len(cels) - 1)
    if len(cels) > 48:
        raise ValueError("clip exceeds native atlas budget")
    atlas = Image.new("RGBA", (SIZE[0] * len(cels), SIZE[1]))
    for i, cel in enumerate(cels):
        atlas.paste(cel, (i * SIZE[0], 0))
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp.webp")
    atlas.save(temp, "WEBP", lossless=True, method=2, exact=True)
    temp.replace(path)
    return anchors, len(cels)


def seconds(title, group, old_seconds=None):
    fixed = {
        "提裙行骑士礼": 3.2,
        "侧耳听风": 3.6,
        "轻闻指间的百合": 4.0,
        "害羞藏进花束": 3.25,
    }
    if title in fixed:
        return fixed[title]
    if old_seconds is not None:
        # Keep musical phrases, naps and active repetitive gestures longer than single reactions.
        base = {
            2: 3.05,
            3.25: 3.65,
            5.4167: 4.45,
            6.4167: 4.85,
            10.8333: 6.30,
            15.5: 7.05,
        }
        t = base[min(base, key=lambda v: abs(old_seconds - v))]
    else:
        t = {
            "待机": 3.65,
            "转向": 3.05,
            "移动": 3.40,
            "触碰": 3.10,
            "拖动": 2.75,
            "碰壁": 2.85,
            "睡觉": 4.60,
            "说话": 3.65,
            "工作": 4.05,
            "招牌": 3.90,
        }.get(group, 4.10)
    if re.search("安睡|小睡|入眠|打盹|八音盒|提琴|圆舞曲|摇篮", title):
        t = max(t, 5.8)
    if re.search("捧|缓缓|聆听|倾听|小心|轻闻|抚平|轻抚", title):
        t += 0.22
    if re.search("跳|摇响|挥手|轻拍|眨|击掌", title):
        t -= 0.13
    return round(t * 20) / 20


def exposure(anchors, duration, title):
    # Time is apportioned by painted beat, independently of any registration cels.
    fps = 20
    total = round(duration * fps)
    n = len(anchors)
    phases = np.linspace(0, 1, n)
    weights = 0.87 + 0.17 * np.cos((phases - 0.46) * np.pi * 2)
    weights[0] = 0.48
    weights[-1] = 0.70
    weights[int((n - 1) * 0.52)] += 0.36
    pos = list(range(n))
    if duration >= 5.6 and not re.search("行礼|谢幕|归档|入睡|披|睡|眠|醒|毯", title):
        mid = int((n - 1) * 0.48)
        end = min(n - 3, mid + 2)
        pos = (
            pos[: end + 1]
            + list(range(end - 1, mid - 1, -1))
            + list(range(mid + 1, end + 1))
            + pos[end + 1 :]
        )
    w = np.array([weights[i] for i in pos])
    cum = np.rint(np.cumsum(w) / sum(w) * total).astype(int)
    timeline = []
    previous = 0
    for j, i in enumerate(pos):
        ticks = max(1, cum[j] - previous)
        previous = cum[j]
        start = anchors[i]
        end = anchors[pos[min(j + 1, len(pos) - 1)]]
        if ticks == 1 or start == end:
            timeline.extend([start] * ticks)
            continue
        for k in range(ticks):
            u = k / ticks
            # Let the inked pose read before stepping through its crisp registration cels.
            fraction = max(0.0, min(1.0, (u - 0.22) / 0.78))
            timeline.append(int(round(start + (end - start) * fraction)))
    timeline[-1] = anchors[-1]
    return timeline
