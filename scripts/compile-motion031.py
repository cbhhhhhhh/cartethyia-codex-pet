"""Bake the 0.3.1 Mac and Windows shared, lossless, painted-cel packs.

The authoring directory contains referenced PNG pages. --legacy is an untouched
0.3.0 art/pets tree. --partial builds available pages into a private staging tree.
"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import shutil
import sys
import tempfile
from PIL import Image
import numpy as np
import painted_cels as cel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from characters import validate

DESC = ROOT / "art/choreography031"
ROLES = json.loads((DESC / "roles.json").read_text())
CATALOG = json.loads((DESC / "repertoire.json").read_text())
MARKET = {
    r["id"]: r for r in json.loads((ROOT / "characters/catalog/roles.json").read_text())
}
BUNDLED = ("cartethyia", "lily")
COUNTS = [6, 8, 8, 4, 5, 8, 6, 6, 6]
MOODS = [
    "calm",
    "calm",
    "curious",
    "curious",
    "happy",
    "happy",
    "focused",
    "focused",
    "sad",
    "sad",
    "calm",
    "happy",
]
FOCUS = {
    ("cartethyia", "提裙行骑士礼"): 0,
    ("cartethyia", "侧耳听风"): 1,
    ("lily", "轻闻指间的百合"): 2,
    ("lily", "害羞藏进花束"): 3,
}
ART_NOTICE = "Unofficial Wuthering Waves fan artwork. Character design © Kuro Games. See NOTICE. The MIT license covers original software."


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def replace_asset(source, destination):
    # Legacy art trees can share an inode with a built-in pack. Replacing the
    # directory entry leaves the original 24-frame atlas usable by older tools.
    dest = Path(destination)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        staged = Path(tmp.name)
    try:
        shutil.copy2(source, staged)
        os.replace(staged, dest)
    finally:
        staged.unlink(missing_ok=True)
    return str(dest)


def put(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".part.json")
    tmp.write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    tmp.replace(p)


def legacy_keys(root, role, entry):
    atlas = Image.open(root / entry["file"]).convert("RGBA")
    w = atlas.width // entry["frames"]
    return [atlas.crop((i * w, 0, (i + 1) * w, atlas.height)) for i in (0, 7, 15, 23)]


def compile_page(spec):
    role, page, items, src, model, original, dest, report_dir, auth = spec
    cache = report_dir / (str(page) + ".json")
    signature = hashlib.sha256(
        src.read_bytes() + Path(__file__).read_bytes() + Path(cel.__file__).read_bytes()
    ).hexdigest()
    focused = [
        (j, auth / role / ("focus-" + str(FOCUS[(role, item["title"])]) + ".png"))
        for j, item in enumerate(items)
        if (role, item["title"]) in FOCUS
    ]
    focus = {j: f for j, f in focused if f.is_file()}
    for k in sorted(focus):
        signature += hashlib.sha256(focus[k].read_bytes()).hexdigest()
    if cache.exists():
        saved = read(cache)
        if saved.get("signature") == signature and all(
            (dest / e["file"]).is_file() for e in saved["clips"].values()
        ):
            return saved
    vet = role in BUNDLED
    rest = cel.neutral(model)
    paints = list(cel.rows(src, len(items), 5 if vet else 8, 4 if vet else 6))
    old = read(original / "pet-plus.json")["clips"] if vet else {}
    result = {}
    stats = []
    for j, (item, poses) in enumerate(zip(items, paints)):
        name = item["title"]
        idx = page * 4 + j
        if vet:
            oldspec = old[name]
            anchors = [rest, *legacy_keys(original, role, oldspec), rest]
            poses = cel.sample(poses, 5)
            ink = [rest]
            for k, (left, right, pose) in enumerate(zip(anchors, anchors[1:], poses)):
                l = cel.solid_box(left)
                r = cel.solid_box(right)
                goal = ((l[3] - l[1]) + (r[3] - r[1])) / 2
                lx, ly = cel.feet(left)
                rx, ry = cel.feet(right)
                ink.extend(
                    [
                        cel.register(
                            pose, goal / pose.height, (lx + rx) / 2, (ly + ry) / 2
                        ),
                        right,
                    ]
                )
            entry = dict(oldspec)
            duration = cel.seconds(
                name, item["group"], len(entry["timeline"]) / entry["fps"]
            )
        else:
            ink = [rest, *cel.normalize_row(poses, side_margin=8), rest]
            entry = dict(
                file="clips/" + item["id"] + ".webp", group=item["group"], weight=1
            )
            if idx in (4, 5, 6):
                entry["travel"] = {4: "step", 5: "return", 6: "float"}[idx]
            duration = cel.seconds(name, item["group"])
        if j in focus:
            rows = list(cel.rows(focus[j], 3, 4, 3))
            box = cel.solid_box(rest)
            ink = [
                rest,
                *cel.normalize_row([v for row in rows for v in row], box[3] - box[1]),
                rest,
            ]
        marks, n = cel.build_strip(ink, dest / entry["file"])
        timeline = cel.exposure(marks, duration, name)
        entry.update(frames=n, fps=20, timeline=timeline, drawnCels=marks)
        result[name] = entry
        stats.append(
            dict(
                title=name,
                id=item["id"],
                frames=n,
                drawings=len(ink) - 2,
                seconds=len(timeline) / 20,
            )
        )
    record = dict(signature=signature, clips=result, stats=stats)
    put(cache, record)
    return record


def gallery(role, auth, dest):
    moods = {}
    images = []
    titles = ROLES[role]["gallery"].split("|")
    for page in range(2):
        src = auth / role / f"portraits-{page}.png"
        drawings = [p for row in cel.rows(src, 2, 3, 3) for p in cel.sample(row, 3)]
        for j, im in enumerate(drawings):
            i = page * 6 + j
            mood = MOODS[i]
            n = moods.get(mood, 0)
            moods[mood] = n + 1
            key = f"{mood}-{n}"
            im.thumbnail((420, 426), cel.LANCZOS)
            portrait = Image.new("RGBA", (448, 448))
            portrait.alpha_composite(im, ((448 - im.width) // 2, 438 - im.height))
            (dest / "portraits").mkdir(exist_ok=True)
            portrait.save(dest / "portraits" / (key + ".png"), optimize=True)
            images.append(
                dict(id=key, title=titles[i], description=titles[i], mood=mood)
            )
    put(dest / "gallery.json", images)


def base_assets(role, auth, dest, rest, legacy=None):
    output = dest / "display"
    output.mkdir(parents=True, exist_ok=True)
    atlas = Image.new("RGBA", (1536, 2288))

    def tile(row, i, im):
        im.save(output / f"{row}-{i}.webp", "WEBP", lossless=True, method=3, exact=True)
        atlas.paste(im.resize((192, 208), cel.LANCZOS), (192 * i, 208 * row))

    for page in range(3):
        src = auth / role / f"base-{page}.png"
        for j, poses in enumerate(cel.rows(src, 3, 8, 5)):
            row = page * 3 + j
            seq = cel.sample(cel.normalize_row(poses), COUNTS[row])
            if row == 0:
                seq[0] = rest
            for i, im in enumerate(seq):
                if row == 0 and i == 0 and legacy is not None:
                    # Preserve the original high-resolution resting cel used by the installed pet.
                    tile(
                        row, i, Image.open(legacy / "display/0-0.webp").convert("RGBA")
                    )
                else:
                    tile(row, i, im)
    if legacy is not None:
        # Cartethyia 1.0.0 included an extra high-resolution idle tile. Older
        # custom mappings may still refer to it directly by its filename.
        extra_idle = legacy / "display" / "0-6.webp"
        if extra_idle.is_file():
            shutil.copy2(extra_idle, output / extra_idle.name)
        for i in range(16):
            row = 9 + i // 8
            col = i % 8
            tile(
                row,
                col,
                Image.open(legacy / "display" / f"{row}-{col}.webp").convert("RGBA"),
            )
    else:
        gaze = [
            p
            for row in cel.rows(auth / role / "gaze.png", 4, 4, 4)
            for p in cel.sample(row, 4)
        ]
        for i, im in enumerate(cel.normalize_row(gaze)):
            tile(9 + i // 8, i % 8, im)
    atlas.save(dest / "spritesheet.webp", "WEBP", lossless=True, method=3, exact=True)


def new_behavior(role, items):
    names = [p["title"] for p in items]
    pick = lambda *ii: [names[i] for i in ii]
    meta = ROLES[role]
    phases = [
        "thinking",
        "working",
        "review",
        "waiting-for-approval",
        "success",
        "error",
    ]
    work = {
        k: dict(clips=pick(*idx), lines=[text])
        for k, idx, text in zip(
            phases, [(21,), (22,), (23,), (24, 25, 26), (27,), (28,)], meta["work"]
        )
    }
    groups = list(dict.fromkeys(x["group"] for x in items[29:]))
    cues = {}
    direct = {
        7: "见到你真好。",
        8: "嗯，我听见了。",
        10: "刚才那一下，你看见了吗？",
        11: "这个送给你。",
        12: "好，站稳啦。",
        13: "哎呀，缓一下。",
        17: "我醒啦。",
        20: "我在听，你慢慢说。",
        31: "谢谢你来看我。",
    }
    for i, title in enumerate(names):
        if i not in direct and i < 18:
            continue
        if 21 <= i <= 28:
            line = meta["lines"][
                (i - 21) % 4
            ]  # A manually played gesture never announces a task outcome.
        elif i in direct:
            line = direct[i]
        elif i >= 32 and i % 2 == 0:
            line = meta["activityLines"][(i - 32) // 16][((i - 32) % 16) // 4]
        elif i % 2 == 0 or i in (29, 30):
            line = meta["lines"][(i // 3) % len(meta["lines"])]
        else:
            continue
        data = {"lines": [line]}
        if i % 3 == 0 or i in (7, 10, 27, 28):
            mood = (
                "sad"
                if i in (13, 28)
                else (
                    "focused"
                    if i in (21, 22, 23)
                    else (
                        "happy"
                        if i in (7, 10, 11, 27)
                        else ["calm", "curious", "happy"][(i // 3) % 3]
                    )
                )
            )
            data["pictures"] = [mood + "-0", mood + "-1"]
        cues[title] = data
    return dict(
        version=1,
        weights=dict(idle=10, turn=5, move=5),
        idle=pick(0, 1),
        turn=pick(2, 3),
        moves=pick(4, 5, 6),
        click=names[7:12],
        drag=pick(12),
        impacts=pick(13, 14),
        whisper=names[18:21],
        work=work,
        cues=cues,
        categories=[
            dict(
                group=g,
                weight=8 if g == "招牌" else 18,
                noMirror=g in ("符印", "手记", "星图", "指挥"),
                actions=[x["title"] for x in items if x["group"] == g],
            )
            for g in groups
        ],
    )


def build(args, role):
    vet = role in BUNDLED
    orig = args.legacy / role
    auth = args.assets
    dest = args.stage / role
    dest.mkdir(parents=True, exist_ok=True)
    summary = args.stage / "reports" / role
    summary.mkdir(parents=True, exist_ok=True)
    entries = read(orig / "repertoire.json") if vet else CATALOG[role]
    model = orig / "display/0-0.webp" if vet else args.stage / (role + "-neutral.png")
    if not vet:
        im = cel.trim(cel.matte(args.masters / (role + ".png")))
        cel.register(im, 252 / im.height).save(model)
    jobs = []
    for pg in range(math.ceil(len(entries) / 4)):
        src = auth / role / (("inbetween-" if vet else "actions-") + f"{pg:02}.png")
        if not src.exists() and args.partial:
            continue
        jobs.append(
            (
                role,
                pg,
                entries[pg * 4 : pg * 4 + 4],
                src,
                model,
                orig,
                dest,
                summary,
                auth,
            )
        )
    records = []
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for r in pool.map(compile_page, jobs):
            records.append(r)
    print(role, sum(len(x["clips"]) for x in records), "clips", flush=True)
    if args.partial:
        return
    clips = {k: v for r in records for k, v in r["clips"].items()}
    if len(clips) != len(entries):
        raise ValueError("missing actions " + role)
    if vet:
        for file in (
            "character.json",
            "gallery.json",
            "repertoire.json",
            "behavior.json",
            "pet.json",
        ):
            shutil.copy2(orig / file, dest / file)
        shutil.copytree(orig / "portraits", dest / "portraits", dirs_exist_ok=True)
        motion = read(orig / "pet-plus.json")
        info = read(dest / "character.json")
        info["version"] = "1.1.0"
        pet = read(dest / "pet.json")
    else:
        info = dict(MARKET[role])
        info.update(
            schemaVersion=1,
            artworkNotice=ART_NOTICE,
            cover="portraits/calm-0.png",
            actionAliases={
                s: entries[i]["title"]
                for s, i in [
                    ("行礼", 31),
                    ("行个礼", 31),
                    ("鞠躬", 31),
                    ("挥手", 7),
                    ("打个招呼", 7),
                    ("眨眼", 10),
                ]
            },
        )
        pet = dict(
            id=role,
            displayName=info["nameEN"],
            description=info["description"],
            spritesheetPath="spritesheet.webp",
            spriteVersionNumber=2,
            displayTiles="display",
        )
        put(dest / "repertoire.json", entries)
        put(dest / "behavior.json", new_behavior(role, entries))
        titles = [e["title"] for e in entries]
        motion = dict(
            idle=titles[29:],
            sleep=[titles[16]],
            waking=[titles[17]],
            bedtime=[titles[15]],
        )
        gallery(role, auth, dest)
    motion.update(version=4, clips=clips)
    put(dest / "pet-plus.json", motion)
    base_assets(role, auth, dest, cel.neutral(model), orig if vet else None)
    pet["displayBaseSHA256"] = hashlib.sha256(
        (dest / "spritesheet.webp").read_bytes()
    ).hexdigest()
    put(dest / "pet.json", pet)
    put(dest / "character.json", info)
    validate(dest)
    put(summary / "audit.json", [s for r in records for s in r["stats"]])
    if args.publish_tree:
        target = ROOT / ("art/pets" if vet else "characters/packs") / role
        shutil.copytree(dest, target, dirs_exist_ok=True, copy_function=replace_asset)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--assets", type=Path, required=True)
    p.add_argument("--masters", type=Path, required=True)
    p.add_argument("--legacy", type=Path, required=True)
    p.add_argument("--stage", type=Path, required=True)
    p.add_argument("--partial", action="store_true")
    p.add_argument("--publish-tree", action="store_true")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("roles", nargs="+", choices=[*BUNDLED, *ROLES])
    args = p.parse_args()
    for role in args.roles:
        build(args, role)
