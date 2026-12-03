"""Measure framing, foot travel and suggested matching poses, without changing any frames.

Use ffmpeg for the review contact sheets. Numeric suggestions still require
checking faces, handedness, prop contact, ground contact and motion direction.
"""
import argparse
import json
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np


def read(file):
    cap=cv2.VideoCapture(str(file))
    fps=cap.get(cv2.CAP_PROP_FPS)
    frames=[]
    metrics=[]
    while True:
        ok, frame=cap.read()
        if not ok:
            break
        if frame.shape[0]==frame.shape[1]*2:  # compact track
            color, matte=np.split(frame,2)
            alpha=matte[:,:,1].astype(np.float32)/255
            mask=np.uint8(alpha>.25)
            rgb=color.astype(np.float32)+85*(1-alpha[:,:,None])
        else:
            g=frame[:,:,1].astype(np.int16)-np.maximum(frame[:,:,0],frame[:,:,2])
            mask=np.uint8(g<max(34,int(np.median(g[:5]))-96))
            rgb=np.where(mask[:,:,None],frame,85)
        _,_,bb,_=cv2.connectedComponentsWithStats(mask)
        bodies=[(x,y,x+w,y+h) for x,y,w,h,n in bb[1:] if n>7]
        if not bodies:
            raise ValueError(f"no subject at frame {len(frames)}")
        rect=[*np.min(bodies,axis=0)[:2],*np.max(bodies,axis=0)[2:]]
        metrics.append([int(p) for p in rect])
        frames.append(cv2.resize(rgb.astype(np.uint8),(96,96),interpolation=cv2.INTER_AREA))
    assert fps==24 and len(frames)>1
    return np.stack(frames).astype(np.float32),np.asarray(metrics)


def joins(frames, lo, hi, gap, top=8):
    # Measure both the change at the cut and the error relative to the
    # outgoing and incoming velocities. Smaller scores are better.
    pairs=[]
    length=len(frames)
    for i in range(max(1,lo),min(hi,length-1)-gap):
        j=np.arange(i+gap,min(hi,length-1))
        d=frames[j]-frames[i]
        velocity=(frames[i]-frames[i-1]+frames[j+1]-frames[j])/2
        err=(np.abs(d)+np.abs(d-velocity)*.55+np.abs(frames[i]-frames[i-1]-frames[j+1]+frames[j])*.2).mean((1,2,3))
        for k in np.argsort(err)[:top]:
            pairs.append((round(float(err[k]),3),i,int(j[k])))
    chosen=[]
    for item in sorted(pairs):
        if all(abs(item[1]-a[1])+abs(item[2]-a[2])>=9 for a in chosen):
            chosen.append(item)
        if len(chosen)==top:
            break
    return chosen


def contact(file, dest, n, cols, size):
    # Take evenly spaced native frames including both endpoints.
    points=np.linspace(0,n-1,cols*3).round().astype(int)
    wanted="+".join("eq(n\\,"+str(i)+")" for i in points)
    sp.run(["ffmpeg","-v","error","-y","-i",str(file),"-vf",
            f"select={wanted},scale={size}:{size}:flags=area,tile={cols}x3:padding=2:color=0x393940",
            "-frames:v","1","-q:v","3",str(dest)],check=True)
    return [int(i) for i in points]


def report(file, out, full):
    f,bb=read(file)
    n=len(f)
    delta=np.abs(np.diff(f,axis=0)).mean((1,2,3))
    result=dict(frames=n,box=[int(x) for x in [*bb.min(0)[:2],*bb.max(0)[2:]]],
                feet=[int(bb[:,3].min()),int(bb[:,3].max())],endDiff=round(float(np.abs(f[0]-f[-1]).mean()),3),
                frameDelta=[round(float(x),3) for x in np.percentile(delta,[0,50,95,100])],
                biggestSteps=(np.argsort(-delta)[:8]+1).tolist())
    if full:
        result["innerMatches"]=joins(f[:,:,::2,:][:,::2],n//5,4*n//5,20)
        result["exitMatches"]=joins(f[:,::2,::2],0,n,15)
    if file.parent.name!="ready":
        result["sheet"]=contact(file,out/(file.stem+".jpg"),n,6,168)
    (out/(file.stem+".json")).write_text(json.dumps(result,indent=2)+"\n")
    print(file,result,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("files",nargs="+",type=Path)
    p.add_argument("--out",type=Path,default=Path("inspect"))
    p.add_argument("--quick",action="store_true")
    a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    for file in a.files:
        report(file,a.out,not a.quick)
