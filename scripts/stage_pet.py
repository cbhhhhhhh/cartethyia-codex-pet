"""Assemble the same base sprite and action pack for both desktop installers."""
import json
import shutil
from pathlib import Path


def stage_pet(root, destination):
    base = root / "art/pets/cartethyia"
    actions = root / "art/performances"
    manifest = json.loads((actions / "pet-plus.json").read_bytes())
    catalog = json.loads((root / "art/repertoire.json").read_bytes())
    if set(manifest["clips"]) != {item["title"] for item in catalog}:
        raise ValueError("Catalogue and action manifest disagree")
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("spritesheet.webp", "pet.json"):
        shutil.copy2(base / name, destination / name)
    shutil.copytree(base / "display", destination / "display", dirs_exist_ok=True)
    for spec in manifest["clips"].values():
        rel = Path(spec["file"])
        file = (actions / rel).resolve()
        if rel.is_absolute() or file.parent != (actions / "clips").resolve() or ".." in rel.parts:
            raise ValueError("Invalid action path")
        if not 1 <= spec["frames"] <= 48 or not 1 <= spec.get("fps", 8) <= 30:
            raise ValueError("Invalid action timing")
        (destination / rel).parent.mkdir(exist_ok=True)
        shutil.copy2(file, destination / rel)
    for name in ("behavior.json","pet-plus.json"):
        shutil.copy2(actions / name, destination / name)


if __name__ == "__main__":
    import sys
    stage_pet(Path(__file__).resolve().parents[1], Path(sys.argv[1]))
