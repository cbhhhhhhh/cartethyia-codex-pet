"""Render release cels on their 20 Hz exposure timelines. Requires Pillow and FFmpeg."""

from pathlib import Path
import argparse
import json
import subprocess
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BUILT_IN = {
    "cartethyia": ("卡提希娅", ["提裙行骑士礼", "侧耳听风"]),
    "lily": ("莉莉", ["轻闻指间的百合", "害羞藏进花束"]),
}
EXTRA = {
    "phrolova": "弗洛洛",
    "phoebe": "菲比",
    "denia": "达妮娅",
    "shorekeeper": "守岸人",
    "sigrika": "西格莉卡",
}
PALETTE = ["#aa5367", "#947341", "#8b6994", "#54859a", "#648161"]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sequence(role, names):
    pack = ROOT / ("art/pets" if role in BUILT_IN else "characters/packs") / role
    roles = read(pack / "repertoire.json")
    # Pick distinctive signature performances from each optional character's own repertoire.
    if not names:
        names = [roles[29]["title"], roles[30]["title"]]
    clips = read(pack / "pet-plus.json")["clips"]
    frames = []
    for name in names:
        clip = clips[name]
        if clip["fps"] != 20:
            raise ValueError(f"{role}/{name} requires a different video timebase")
        strip = Image.open(pack / clip["file"]).convert("RGBA")
        width = strip.width // clip["frames"]
        painted = [
            strip.crop((i * width, 0, (i + 1) * width, strip.height))
            for i in range(clip["frames"])
        ]
        frames.extend((painted[i], name) for i in clip["timeline"])
    resting = frames[-1][0]
    return frames + [(resting, "待机")] * 20


def font(size):
    for path in [
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]:
        if Path(path).is_file():
            return ImageFont.truetype(path, size=size)
    raise FileNotFoundError("Install a CJK font for the release sample")


def render(output, roles, names, sets):
    groups = [sequence(role, actions) for role, actions in zip(roles, sets)]
    bar, cell, height = 44, 300, 416
    width = cell * len(roles)
    label, small = font(20), font(16)
    base = Image.new("RGB", (width, height), "#f8f6f2")
    pen = ImageDraw.Draw(base)
    for i, name in enumerate(names):
        x = cell * i
        pen.rounded_rectangle(
            (x + 8, 9, x + cell - 9, height - 9),
            17,
            fill="#fffdfa",
            outline="#ded9d4",
            width=1,
        )
        pen.text((x + cell / 2, 24), name, anchor="mt", font=label, fill=PALETTE[i])
    output.parent.mkdir(parents=True, exist_ok=True)
    nframes = max(map(len, groups))

    def release_frames():
        for t in range(nframes):
            out = base.copy()
            for i, group in enumerate(groups):
                art, caption = group[min(t, len(group) - 1)]
                if art.size != (288, 312):
                    raise ValueError(f"Unexpected source cell {art.size}")
                # At 1:1 scale, source alpha is composited exactly once.
                out.paste(art, (cell * i + (cell - art.width) // 2, bar + 9), art)
                ImageDraw.Draw(out).text(
                    (cell * (i + 0.5), height - 42),
                    caption,
                    anchor="mt",
                    font=small,
                    fill="#50494e",
                )
            yield out

    if output.suffix == ".webp":
        frames = list(release_frames())
        frames[0].save(
            output,
            save_all=True,
            append_images=frames[1:],
            duration=50,
            loop=0,
            lossless=True,
            method=4,
        )
    elif output.suffix == ".mp4":
        command = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{width}x{height}",
            "-framerate",
            "20",
            "-i",
            "pipe:0",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "13",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output),
        ]
        proc = subprocess.Popen(command, stdin=subprocess.PIPE)
        try:
            for frame in release_frames():
                proc.stdin.write(frame.tobytes())
        finally:
            proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg failed to encode the sample")
    else:
        raise ValueError("Use an .mp4 or animated .webp output")
    print(output.name, nframes, "source exposures,", nframes / 20, "seconds")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--optional", action="store_true")
    args = ap.parse_args()
    if args.optional:
        render(args.output, list(EXTRA), list(EXTRA.values()), [[] for _ in EXTRA])
    else:
        render(
            args.output,
            list(BUILT_IN),
            [v[0] for v in BUILT_IN.values()],
            [v[1] for v in BUILT_IN.values()],
        )
