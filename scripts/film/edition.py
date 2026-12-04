"""Build independently installable movie editions. Old clients keep their catalog."""
import argparse
import json
from pathlib import Path
import tempfile

from package import ROOT, SHOW, assemble, characters, read, write

ED = ROOT / "characters/film/editions"
OUT = ROOT / "dist/characters"
ORDER = ["cartethyia", "lily", "phrolova", "phoebe", "denia", "shorekeeper", "sigrika"]


def original(role):
    return ROOT / ("art/pets" if role in ORDER[:2] else "characters/packs") / role


def version(role):
    return "2.1.0" if role == "cartethyia" else "2.0.0"


def performances(role):
    if role == "cartethyia":
        return SHOW, {}
    spec = read(ED / role / "design.json")
    shows, aliases = {}, {}
    for item in spec["shows"]:
        key = item["id"]
        shows[key] = (item["title"], *item["lines"], item["mood"])
        for term in item.get("aliases", []):
            if term in aliases:
                raise ValueError(f"Duplicate action alias {term}")
            aliases[term] = key
    return shows, aliases


def build(role, media):
    cuts = read(ED / role / "cuts.json")
    shows, aliases = performances(role)
    directions = sorted(c["gazeIndex"] for c in cuts if "gazeIndex" in c)
    if directions != list(range(16)) or len({c["id"] for c in cuts}) != len(cuts):
        raise ValueError("Missing gaze directions or duplicate movie ID")
    if not set(shows).issubset(c["id"] for c in cuts):
        raise ValueError("Missing a requested performance")
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / f"{role}-{version(role)}.petpack"
    with tempfile.TemporaryDirectory(dir=OUT) as scratch:
        stage = Path(scratch) / "pack"
        stage.mkdir()
        info = assemble(media, stage, original=original(role), cuts=cuts, shows=shows,
                        aliases=aliases, version=version(role), include_classic=True)
        record = characters.export(stage, Path(scratch) / dest.name)
        (Path(scratch) / dest.name).replace(dest)
    dest.with_name(dest.name + ".sha256").write_text(record["sha256"] + "  " + dest.name + "\n")
    record.update(name=info["name"], bytes=dest.stat().st_size,
                  url=f"https://github.com/{characters.REPO}/releases/download/pack-{role}-v{version(role)}/{dest.name}")
    write(ED / role / "release.json", record)
    print(role, version(role), record["bytes"], record["sha256"], flush=True)


def catalog():
    data = read(ROOT / "characters/index-film.json")
    records = [read(ED / role / "release.json") for role in ORDER]
    for role, rec in zip(ORDER, records):
        if (rec["id"], rec["version"]) != (role, version(role)):
            raise ValueError("Wrong release metadata")
    data["characters"] = records
    write(ROOT / "characters/index-042.json", data)
    cards(records)


def cards(records=None):
    """Keep sprite-only clients and their build scripts on the five-card catalog."""
    sizes = {item["id"]:item["bytes"] for item in records or []}
    result = []
    for role in ORDER[1:]:
        info = read(original(role) / "character.json")
        card = {k: info[k] for k in ("id","name","nameEN","shortName","description","persona")}
        card.update(cover=role+".webp", version=version(role))
        if role in sizes:
            card["bytes"] = sizes[role]
        if not (ROOT / "characters/catalog" / card["cover"]).is_file():
            raise ValueError("Missing offline thumbnail " + role)
        result.append(card)
    write(ED / "catalog.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=ORDER+["catalog"])
    parser.add_argument("media", type=Path, nargs="?")
    args = parser.parse_args()
    if args.role == "catalog":
        catalog()
    elif args.media:
        build(args.role, args.media)
    else:
        parser.error("Supply the directory containing this character's approved movies.")
