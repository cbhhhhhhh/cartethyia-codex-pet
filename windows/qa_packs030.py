"""Verify the installed bytes against the independently released archives and exercise both pose sets."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile

parser=argparse.ArgumentParser()
parser.add_argument("install",type=Path)
parser.add_argument("cache",type=Path)
parser.add_argument("output",type=Path)
args=parser.parse_args()
root=args.install.resolve()
sys.path[:0]=[str(root/"windows"),str(root/"src")]
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
from common import read
import characters
from pet import Pet,ROWS,COUNTS
app=QApplication([])
result={}
for row in read(root/"characters/index.json",{})["characters"]:
    role=row["id"]
    path=args.cache/f"{role}-{row['version']}.petpack"
    assert characters.digest(path)==row["sha256"]
    payload=characters.root(role)
    assert payload.is_relative_to(root)
    with zipfile.ZipFile(path) as z:
        names=set(z.namelist())
        assert names=={f.relative_to(payload).as_posix() for f in payload.rglob("*") if f.is_file()}
        expected=json.loads(z.read("checksums.json"))
        assert all(characters.digest(payload/name)==sha for name,sha in expected.items())
        assert hashlib.sha256(z.read("checksums.json")).hexdigest()==characters.digest(payload/"checksums.json")
    info=characters.validate(payload)
    cfg=read(root/"examples/config.json",{});cfg.update(pack=role,randomActions=False)
    pet=Pet(cfg)
    pic=QImage(str(payload/"spritesheet.webp"))
    assert pic.size().width()==1536 and pic.height()==2288
    # Check atlas cells and the same time-index function used by the real renderer.
    clip_frames=0
    timings=set()
    distinct=[]
    keyposes=[]
    blank=0
    for title,clip in pet.clips.items():
        cell=QImage(str(payload/clip["file"]))
        assert not cell.isNull() and cell.width()%clip["frames"]==0 and clip["frames"]==24
        timeline=clip.get("timeline") or list(range(clip["frames"]))
        assert [Pet.frame_index(clip,(i+.01)/clip["fps"]) for i in range(len(timeline))]==timeline
        pet.play(title)
        assert abs(pet.until-pet.started-len(timeline)/clip["fps"])<.00001
        clip_frames+=clip["frames"]
        timings.add(round(pet.until-pet.started,4))
        w=cell.width()//clip["frames"]
        signatures=[]
        for idx in range(clip["frames"]):
            im=cell.copy(idx*w,0,w,cell.height()).convertToFormat(QImage.Format_RGBA8888)
            pixels=bytes(im.constBits())
            if not any(pixels[3::4]):blank+=1
            signatures.append(hashlib.sha256(pixels).digest())
        distinct.append(len(set(signatures)))
        keyposes.append(len({signatures[i] for i in (0,6,12,18)}))
    def signature(image):
        return hashlib.sha256(bytes(image.constBits())).hexdigest()
    gaze={signature(pic.copy(i%8*192,(9+i//8)*208,192,208)) for i in range(16)}
    assert len(gaze)==16
    pics=read(payload/"gallery.json",[])
    assert len(pet.clips)==109 and len(pics)==10 and len(ROWS)==9
    assert all((payload/"portraits"/(p["id"]+".png")).is_file() for p in pics)
    assert min(distinct)==24 and min(keyposes)==4 and not blank and len(timings)==6
    cues=pet.behavior.get("cues",{})
    result[role]=dict(version=info["version"],pack_sha256=row["sha256"],verified_files=len(names),independent_clips=len(pet.clips),
        animated_frames=clip_frames,distinct_frames_min=min(distinct),distinct_keyposes_min=min(keyposes),blank_frames=blank,
        duration_seconds=sorted(timings),action_cues=len(cues),pictured_cues=sum(bool(c.get("pictures")) for c in cues.values()),actual_timeline_durations=109,base_states=len(ROWS),distinct_gaze_cells=len(gaze),illustrations=len(pics))
    pet.close()
args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
print(json.dumps(result))
