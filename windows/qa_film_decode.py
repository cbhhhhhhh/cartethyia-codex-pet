"""Full native decode on both Windows editions; independent FFmpeg edge/alpha spot checks."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
import subprocess as sp
import time
from PIL import Image
import numpy as np

def exercise(job):
    key,file,frames,exe=job
    n=0
    with sp.Popen([str(exe),str(file),"48"],stdout=sp.PIPE,stderr=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW) as p:
        while block:=p.stdout.read(262144):n+=len(block)
        err=p.stderr.read()
        if p.wait()!=0:raise RuntimeError(key+" "+err.decode(errors="replace"))
    assert n==frames*48**2*4,(key,n,frames)
    return frames

def compare(exe,file,side):
    raw=sp.check_output([str(exe),str(file),str(side),"1"])
    native=np.frombuffer(raw,np.uint8).reshape(side,side,4)
    args=["ffmpeg","-v","error","-i",str(file),"-frames:v","1","-f","rawvideo","-pix_fmt","bgr24","pipe:1"]
    ff=np.frombuffer(sp.check_output(args),np.uint8).reshape(2*side,side,3)
    alpha=ff[side:,:,0]
    rgb=np.minimum(ff[:side],alpha[:,:,None])
    diff=np.abs(native.astype(np.int16)-np.dstack([rgb,alpha]).astype(np.int16))
    edge=(alpha>5)&(alpha<250)
    scores=dict(alphaMean=float(diff[:,:,3].mean()),edgeRGBMean=float(diff[edge,:3].mean()),colorMean=float(diff[:,:,:3].mean()),zeroOutside=bool((native[native[:,:,3]==0,:3]==0).all()),premultiplied=bool((native[:,:,:3]<=native[:,:,3,None]).all()))
    assert scores["zeroOutside"] and scores["premultiplied"] and scores["alphaMean"]<1 and scores["edgeRGBMean"]<8 and scores["colorMean"]<2,scores
    return {k:round(v,3) if type(v)==float else v for k,v in scores.items()}

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("install",type=Path);a.add_argument("home",type=Path);a.add_argument("out",type=Path);a.add_argument("--workers",type=int,default=2)
    args=a.parse_args()
    exe=(args.install/"FilmDecode.exe").resolve()
    home=args.home.resolve();started=time.monotonic()
    rows=[]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for role in sorted((home/"characters").iterdir()):
            if not (role/"current.json").exists():continue
            ver=json.loads((role/"current.json").read_bytes())["version"]
            base=role/"versions"/ver;hd=home/"film-2k"/role.name/ver
            book=json.loads((base/"pet-plus.json").read_bytes());clips=book["clips"]
            jobs=[(v["film"]["id"],p/v["file"],v["frames"],exe) for v in clips.values() for p in (base,hd)]
            counts=list(pool.map(exercise,jobs))
            idle=clips[book["states"]["idle"]]["file"]
            row=dict(id=role.name,tracks=len(jobs),decoded=sum(counts),standard=compare(exe,base/idle,640),portable=compare(exe,hd/idle,2048))
            rows.append(row)
            print(json.dumps(row),flush=True)
    assert len(rows)==7
    args.out.parent.mkdir(exist_ok=True,parents=True)
    args.out.write_text(json.dumps(dict(decoderSHA256=hashlib.sha256(exe.read_bytes()).hexdigest(),roles=rows,duration=round(time.monotonic()-started,2)),indent=2),encoding="utf8")
