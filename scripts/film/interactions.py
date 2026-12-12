"""Append reviewed full-body clips to the exact signed 0.4.3 releases.

Source material is never overwritten. No training, uploader, or remote credentials.
"""

import argparse
from pathlib import Path
import shutil
import sys
import tempfile
from package import poster
import characters as c
import packparts as pp

ROOT = Path(__file__).resolve().parents[2]
SOURCE = c.read(ROOT / "characters/index-043.json")["characters"]
PROFILES = c.read(ROOT / "src/companions.json")
ACTIONS = {
    "caress": ("蹭蹭你的手心", "摸头"),
    "poke": ("咦，谁戳了我", "轻戳"),
    "doze": ("忍不住打个盹", "打瞌睡"),
    "awaken": ("醒来伸个懒腰", "睡醒"),
    "peek": ("悄悄探头", "探出头"),
    "blush": ("捧着脸害羞", "害羞"),
    "balance": ("站稳再整理衣摆", "站稳"),
    "keepsake": ("", "专属互动"),
}
# Written for the interaction, so a chat never needs a model call to acknowledge a gesture.
CUES = {
    "cartethyia": [
        "差点梦到上次那段曲子了。",
        "好了，翻开手记的下一页。",
        "这里也能看见你呢。",
        "诶？我脸上写得这么明显吗？",
        "别担心，我站稳了。",
        "一、二、三……听，这里该轻一点。",
    ],
    "lily": [
        "在花香里打了个小盹。",
        "唔，发辫睡歪了吗？",
        "这里有一点熟悉的香气。",
        "我借花瓣挡一挡脸，好不好？",
        "花还在，没弄丢。",
        "靠近一点，今天是淡淡的百合香。",
    ],
    "phrolova": [
        "只是让这一小节安静下来。",
        "下一段，由我起拍。",
        "原来你在这边。",
        "刚才那一拍，不许笑。",
        "一点小小的变奏而已。",
        "曲终。只向这一位观众致意。",
    ],
    "phoebe": [
        "我好像……偷偷睡着了一下。",
        "又有精神啦！",
        "啊，找到你了！",
        "夸得我都有些不好意思啦。",
        "帽子还在，放心吧！",
        "愿你今天遇见一件小小的好事。",
    ],
    "denia": [
        "刚才那下可不许拍照。",
        "满格复活！",
        "嘿，抓到你啦！",
        "我才没有脸红……好吧，有一点。",
        "这叫临场发挥！",
        "耶，今天也配合得很棒！",
    ],
    "shorekeeper": [
        "刚刚闭眼时，我仍听见了你的声音。",
        "我醒着。慢慢来就好。",
        "从这里也能看见你。",
        "这样的心情，我想留久一点。",
        "脚下已经很稳了。",
        "看，指尖也能留住一双蝶翼。",
    ],
    "sigrika": [
        "只睡了这么一小会儿！",
        "好，充满精神再出发！",
        "你是不是藏在这里？",
        "哎呀，被你看见了。",
        "稳住，漂亮！",
        "给你一点我的力气，加油！",
    ],
}


def build(rec, args):
    role = rec["id"]
    version = "2.3.0" if role == "cartethyia" else "2.2.0"
    profile = PROFILES[role]
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    if args.sample:
        pp.require(out.resolve().is_relative_to((ROOT / ".build").resolve()))
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        work = Path(tmp)
        for kind, v in rec["components"].items():
            path = args.source / v["file"]
            pp.require(c.digest(path) == v["sha256"])
            pp.require(pp.stamp(pp.extract(path, work / kind)) == v["manifest"])
        base = work / "standard"
        meta = c.validate(base)
        rep = c.read(base / "repertoire.json")
        book = c.read(base / "pet-plus.json")
        behavior = c.read(base / "behavior.json")
        pp.require(pp.stamp(book) == rec["timeline"] == meta["timeline"] and len(book["clips"]) == 51)
        adding = []
        for i, (name, (title, alias)) in enumerate(ACTIONS.items()):
            if args.sample and name != args.sample:
                continue
            take = role + "_" + name
            key = "bond-" + name
            title = title or profile["gift"]
            pp.require(title not in book["clips"])
            stem = "films/" + key
            for part, suffix in (
                ("standard", "-small.mov"),
                ("standard", ".mask"),
                ("web", ".mp4"),
                ("hd", ".mov"),
            ):
                shutil.copyfile(args.ready / (take + suffix), work / part / (stem + suffix))
            n = (base / (stem + ".mask")).stat().st_size // 1152
            pp.require(65 <= n <= 260)
            image = "posters/" + key + ".png"
            poster(work / "web" / (stem + ".mp4"), n // 2, base / image)
            details = dict(
                id=key,
                master=stem + ".mov",
                native=stem + "-small.mov",
                mask=stem + ".mask",
                exits=[],
            )
            clip = dict(
                file=stem + ".mp4",
                frames=n,
                fps=24,
                group="互动",
                system=False,
                film=details,
                poster=image,
            )
            book["clips"][title] = clip
            rep.append(
                dict(
                    id=key,
                    title=title,
                    group="互动",
                    system=False,
                    master=details["master"],
                    poster=image,
                )
            )
            meta["actionAliases"][alias] = title
            line = profile["touch"][i] if i < 2 else CUES[role][i - 2]
            behavior["cues"][title] = dict(lines=[line], pictures=[])
            adding.append(title)
        behavior["categories"].append(dict(group="互动", weight=1, noMirror=True, actions=adding))
        c.put(base / "pet-plus.json", book)
        c.put(base / "behavior.json", behavior)
        c.put(base / "repertoire.json", rep)
        meta.update(timeline=pp.stamp(book), version=version)
        for k in ["web", "hd"]:
            folder = work / k
            c.put(
                folder / "part.json",
                dict(id=role, version=version, component=k, timeline=meta["timeline"]),
            )
            sums = pp.files(folder)
            c.put(folder / c.SUMS, sums)
            meta["components"][k] = {key: val for key, val in sums.items() if key != "part.json"}
        c.put(base / c.META, meta)
        c.put(base / c.SUMS, pp.files(base))
        c.validate(base)
        clips = book["clips"]
        entry = dict(
            rec,
            version=version,
            timeline=meta["timeline"],
            components={},
            frames=sum(x["frames"] for x in clips.values()),
            clips=len(clips),
        )
        for k in ["standard", "hd", "web"]:
            if k != "standard":
                pp.validate_part(base, work / k)
            file = f"{role}-{version}" + ("-mac.petpack" if k == "standard" else f"-{k}.petpart")
            info = pp.archive(work / k, out / file)
            info["url"] = (
                f"https://github.com/{c.REPO}/releases/download/pack-{role}-v{version}/{file}"
            )
            entry["components"][k] = info
        (out / f"{role}-{version}-SHA256SUMS.txt").write_text(
            "".join(f"{a['sha256']}  {a['file']}\n" for a in entry["components"].values())
        )
        c.put(out / (role + ".json"), entry)
        print(role, version, len(clips), entry["frames"], flush=True)


def index(out):
    entries = [c.read(out / (r["id"] + ".json")) for r in SOURCE]
    for e in entries:
        pp.require(e["clips"] == 59 and len(e["components"]) == 3)
        for a in e["components"].values():
            pp.require(c.digest(out / a["file"]) == a["sha256"])
    catalog = c.read(ROOT / "characters/catalog/roles-043.json")
    for x in catalog:
        e = next(i for i in entries if i["id"] == x["id"])
        x.update(version=e["version"], clips=e["clips"], bytes=e["components"]["standard"]["bytes"])
    c.put(ROOT / "characters/catalog/roles-070.json", catalog)
    c.put(
        ROOT / "characters/index-070.json",
        dict(schemaVersion=2, platform="macos-arm64", minimumPlayer="0.7.0", characters=entries),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=["index", "all", *PROFILES])
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--ready", type=Path, required=True)
    parser.add_argument("--sample", choices=ACTIONS)
    parser.add_argument("--out", type=Path, default=ROOT / "dist/070-packs")
    a = parser.parse_args()
    if a.role != "index":
        for r in SOURCE:
            if a.role in ("all", r["id"]):
                build(r, a)
    if a.role in ("all", "index") and not a.sample:
        index(a.out)
