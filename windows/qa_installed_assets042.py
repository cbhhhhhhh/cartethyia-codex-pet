"""Verify all installed bundled role bytes, including old-file cleanup and installer identity."""
import argparse,hashlib,json,zipfile
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument("install",type=Path);ap.add_argument("pack",type=Path);ap.add_argument("exe",type=Path);ap.add_argument("output",type=Path)
a=ap.parse_args();root=a.install.resolve();base=root/"src/pets/cartethyia"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
meta=json.loads((root/"windows-build.json").read_bytes())
assert meta["version"]=="0.4.2" and not meta["modified"]
with zipfile.ZipFile(a.pack) as z:
    sums=json.loads(z.read("checksums.json"))
    sums["checksums.json"]=hashlib.sha256(z.read("checksums.json")).hexdigest()
index=json.loads((root/"characters/index-042.json").read_bytes())["characters"]
assert len(index)==7 and sha(a.pack)==next(i["sha256"] for i in index if i["id"]=="cartethyia")
installed={f.relative_to(base).as_posix():sha(f) for f in base.rglob("*") if f.is_file()}
assert sums==installed,(list(set(installed)-set(sums))[:5],list(set(sums)-set(installed))[:5])
assert [p.name for p in (root/"src/pets").iterdir() if (p/"pet.json").is_file()]==["cartethyia"]
source=Path(__file__).resolve().parents[1]/"characters"
assert sha(root/"characters/catalog/roles.json")==sha(source/"film/editions/catalog.json")
cards=json.loads((root/"characters/catalog/roles.json").read_bytes())
assert {c["id"] for c in cards}=={c["id"] for c in index if c["id"]!="cartethyia"}
for c in cards:assert sha(root/"characters/catalog"/c["cover"])==sha(source/"catalog"/c["cover"])
result={"offlineCatalogCardsAndCovers":len(cards),"version":meta,"installerSHA256":sha(a.exe),"decoderSHA256":sha(root/"FilmDecode.exe"),"bundled":["cartethyia"],"installedFiles":len(sums),"roleCatalogEntries":len(index),"portableCatalogEntries":len(json.loads((root/"characters/windows-film-042.json").read_bytes())["characters"]),"allInstalledDigestsMatchPublicPetpack":True}
a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2),encoding="utf8");print(json.dumps(result))
