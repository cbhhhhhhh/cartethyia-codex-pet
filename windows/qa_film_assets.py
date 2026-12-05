"""Verify published role and 2K archives into an isolated profile. No installed settings used."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"windows"),str(ROOT/"src")]
import characters
import film_assets

def verify(entry,assets):
    role,ver=entry["id"],entry["version"]
    stem=f"{role}-{ver}"
    archive=assets/(stem+".petpack")
    hd=assets/(stem+"-portable-2k.zip")
    if characters.digest(archive)!=entry["sha256"] or archive.stat().st_size!=entry["bytes"]:
        raise ValueError(role+" petpack SHA-256")
    meta=characters.install(archive,entry)
    base=characters.latest_root(role)
    clips=characters.read(base/"pet-plus.json")["clips"]
    if len(clips)!=51 or sum(not s.get("system",False) for s in clips.values())!=12:
        raise ValueError(role+" clip counts")
    for title,s in clips.items():
        if film_assets.mp4_info(base/s["file"])!=(640,1280,s["frames"]): raise ValueError(role+" standard track geometry/count")
        if (base/s["film"]["mask"]).stat().st_size!=1152*s["frames"]:raise ValueError(role+" mask")
        if (base/s["poster"]).stat().st_size<32:raise ValueError(role+" poster")
    full=film_assets.install_hd(hd,base)
    report=dict(id=role,version=ver,tracks=len(clips),selectable=12,gaze=sum("gazeIndex" in s["film"] for s in clips.values()),frames=sum(s["frames"] for s in clips.values()),petpack=entry["sha256"],portable=characters.digest(hd),masterAndPortableVerified=51)
    print(json.dumps(report),flush=True)
    return report

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--assets",required=True,type=Path);ap.add_argument("--home",required=True,type=Path);ap.add_argument("--output",required=True,type=Path)
    a=ap.parse_args()
    if a.home.resolve()==characters.support().resolve(): raise SystemExit("Use an isolated QA home")
    os.environ["PET_PLUS_HOME"]=str(a.home.resolve())
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(lambda e:verify(e,a.assets),characters.read(ROOT/"characters/index-042.json")["characters"]))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps({"roles":rows,"tracks":sum(v["tracks"] for v in rows),"frames":sum(v["frames"] for v in rows)},ensure_ascii=False,indent=2)+"\n",encoding="utf8")
