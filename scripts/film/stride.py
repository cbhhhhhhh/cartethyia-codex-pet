"""Estimate window travel from the support shoe of a centered side-on walk.

This tool only reports measurements. Review each span against the actual feet
before recording it in the manifest. Exclude props from the measuring strip.
"""
import argparse
import json
import cv2
import numpy as np


def measure(path, start, end, direction, left, right, floor):
    cap=cv2.VideoCapture(str(path))
    samples=[]
    prev=None
    for i in range(end):
        ok,frame=cap.read()
        if not ok:
            raise ValueError("Short movie")
        if i<start:
            continue
        h=len(frame)
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        if prev is not None:
            flow=cv2.calcOpticalFlowFarneback(prev,gray,None,.5,4,21,4,7,1.5,0)
            stripe=prev[floor-17:floor+6,left:right]
            vx=flow[floor-17:floor+6,left:right,0][stripe<130]
            # Dark shoe edges close to ground. A lifted foot has no samples.
            val=float(np.median(vx))*direction if len(vx)>24 else np.nan
            samples.append(val if -2<=val<=h*.06 else np.nan)
        prev=gray
    values=np.array(samples)
    valid=np.where(np.isfinite(values))[0]
    if len(valid)<4:
        raise ValueError("No reliable support shoe track")
    velocity=np.maximum(0,np.interp(np.arange(len(values)),valid,values[valid]))
    velocity=np.convolve(np.pad(velocity,(2,2),mode="edge"),[.1,.2,.4,.2,.1],mode="valid")
    distance=np.r_[0,np.cumsum(velocity)]*1044/h
    points=sorted(set([*range(0,len(distance),4),len(distance)-1]))
    return dict(travelFrames=[start,end],facesRight=direction<0,
                stride=[[start+i,int(round(distance[i]))] for i in points])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path")
    p.add_argument("start",type=int)
    p.add_argument("end",type=int)
    p.add_argument("--leftward",action="store_true")
    p.add_argument("--strip",nargs=3,type=int,default=[100,508,544],metavar=("LEFT","RIGHT","FLOOR"))
    a=p.parse_args()
    print(json.dumps(measure(a.path,a.start,a.end,1 if a.leftward else -1,*a.strip)))
