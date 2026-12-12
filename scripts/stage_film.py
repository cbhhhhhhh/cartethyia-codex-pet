"""Stage the pinned movie pack into a fresh Mac build, offline when cached."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
import characters


def stage(destination):
    index = json.loads((ROOT/"characters/index-043.json").read_text(encoding="utf-8"))
    item = next(x for x in index["characters"] if x["id"] == "cartethyia")
    v = item["version"]
    characters.version(v)
    item = dict(item,**item["components"]["standard"])
    filename = f"cartethyia-{v}-mac.petpack"
    url = f"https://github.com/{characters.REPO}/releases/download/pack-cartethyia-v{v}/{filename}"
    if item["url"] != url:
        raise ValueError("Unexpected movie pack URL")
    archive = ROOT/"dist/characters"/filename
    archive.parent.mkdir(parents=True, exist_ok=True)
    if not archive.exists():
        print(f"Downloading pinned Cartethyia {v} to {archive}", flush=True)
        with tempfile.TemporaryDirectory(dir=archive.parent) as tmp:
            partial = Path(tmp)/filename
            with urlopen(url, timeout=120) as response, partial.open("wb") as dst:
                while chunk := response.read(1024*1024):
                    if dst.tell()+len(chunk) > characters.MAX_BYTES:
                        raise ValueError("Movie pack too large")
                    dst.write(chunk)
            if characters.digest(partial) != item["sha256"]:
                raise ValueError("Movie pack download failed checksum verification")
            partial.replace(archive)
    if characters.digest(archive) != item["sha256"]:
        raise ValueError(f"Wrong cached pack. Move {archive} aside and rebuild.")
    # Install only into an isolated profile. This also checks the inner file list.
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        os.environ["PET_PLUS_HOME"] = str(Path(tmp).resolve())
        characters.install(archive,item)
        path = characters.root("cartethyia")
        if characters.metadata(path).get("motionFormat") != 2:
            raise ValueError("Expected movie pack")
        shutil.move(str(path),destination)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
