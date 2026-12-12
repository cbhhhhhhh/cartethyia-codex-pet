"""Rebuild a release set in isolation from the pinned 0.4.2 archives."""

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import characters as c
import packparts as pp


def one(rec, src, out):
    role = rec["id"]
    version = "2.2.0" if role == "cartethyia" else "2.1.0"
    stem = f"{role}-{version}"
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out) as td:
        work = Path(td)
        if src.is_file():
            pp.require(c.digest(src) == rec["sha256"], "原版角色包与发布清单不符")
            raw = work / "original"
            pp.extract(src, raw)
        else:
            raw = src
            pp.checked(raw)
        meta = c.validate(raw)
        pp.require((meta["id"], meta["version"]) == (role, rec["version"]))
        data = pp.split(raw, work, version)
        c.validate(work / "standard")
        book = c.read(work / "standard" / "pet-plus.json")
        clips = book["clips"]
        pp.require(len(clips) == 51 and sum("gazeIndex" in v["film"] for v in clips.values()) == 16)
        entry = dict(
            id=role,
            version=version,
            name=meta["name"],
            sourceVersion=meta["version"],
            sourceManifest=pp.stamp(c.read(raw / c.SUMS)),
            timeline=data["timeline"],
            components={},
            frames=sum(s["frames"] for s in clips.values()),
            clips=len(clips),
        )
        for k in ["standard", "hd", "web"]:
            file = stem + ("-mac.petpack" if k == "standard" else f"-{k}.petpart")
            info = pp.archive(work / k, out / file)
            info["url"] = f"https://github.com/{c.REPO}/releases/download/pack-{role}-v{version}/{file}"
            entry["components"][k] = info
        c.put(out / (role + ".json"), entry)
        (out / (stem + "-SHA256SUMS.txt")).write_text(
            "".join(f"{i['sha256']}  {i['file']}\n" for i in entry["components"].values())
        )
        print(
            role, entry["frames"], {k: v["bytes"] for k, v in entry["components"].items()}, flush=True
        )


def index(out):
    entries = [c.read(out / (r["id"] + ".json")) for r in source]
    catalog = c.read(ROOT / "characters/film/editions/catalog.json")
    for x in catalog:
        r = next(e for e in entries if e["id"] == x["id"])
        x.update(bytes=r["components"]["standard"]["bytes"], version=r["version"])
    c.put(ROOT / "characters/catalog/roles-043.json", catalog)
    c.put(
        ROOT / "characters/index-043.json",
        dict(schemaVersion=2, platform="macos-arm64", minimumPlayer="0.4.3", characters=entries),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("role")
    parser.add_argument("source", nargs="?", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "dist/043-packs")
    args = parser.parse_args()
    source = c.read(ROOT / "characters/index-042.json")["characters"]
    if args.role == "index":
        index(args.out)
    else:
        one(next(r for r in source if r["id"] == args.role), args.source, args.out)
