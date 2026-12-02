"""Create reproducible pack downloads and the app's human-triggered update catalog."""
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from characters import REPO, export, metadata
out=ROOT/"dist/characters"
out.mkdir(parents=True,exist_ok=True)
records=[]
catalog = json.loads((ROOT/"characters/catalog/roles.json").read_text())
for role in ["cartethyia","lily"] + [item["id"] for item in catalog]:
    source=(ROOT/"art/pets" if role in ("cartethyia","lily") else ROOT/"characters/packs")/role
    info=metadata(source)
    name=f"{role}-{info['version']}.petpack"
    archive=out/name
    entry=export(source,archive)
    (out/(name+".sha256")).write_text(entry["sha256"]+"  "+name+"\n")
    records.append(dict(entry,name=info["name"],url=f"https://github.com/{REPO}/releases/download/pack-{role}-v{info['version']}/{name}"))
index=ROOT/"characters/index.json"
index.parent.mkdir(exist_ok=True)
index.write_text(json.dumps(dict(schemaVersion=1,characters=records),ensure_ascii=False,indent=2)+"\n")
