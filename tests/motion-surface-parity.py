"""Compare two actual macOS Core Animation rows with the matching native rendered row."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

roles = ("cartethyia","lily","phrolova","phoebe","denia","shorekeeper","sigrika")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("screenshots",type=Path)
parser.add_argument("output",type=Path)
args=parser.parse_args()
result={"source":"ScreenCaptureKit, isolated first-party AppKit window","roles":{}}
failed=[]
def hit_overlap(tile,mask):
    small=cv2.resize(tile.astype(np.float32),(mask.shape[1],mask.shape[0]),interpolation=cv2.INTER_AREA)
    background=np.median(small[:3],axis=(0,1))
    painted=np.max(abs(small-background),axis=2)>15
    near_paint=cv2.dilate(painted.astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)
    near_mask=cv2.dilate(mask.astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)
    return dict(visibleMatch=round(float((mask & near_paint).sum()/max(1,mask.sum())),5),
                coverage=round(float((painted & near_mask).sum()/max(1,painted.sum())),5))

for role in roles:
    image=np.array(Image.open(args.screenshots/(role+".png")).convert("RGB"),dtype=np.int16)
    height,width=image.shape[:2]
    assert (width,height)==(1440,936)
    h,w=height//3,width//5
    reference=image[2*h:]
    samples=[]
    for row,state in enumerate(("held","runningKeyframe")):
        for col in range(5):
            a=image[row*h:(row+1)*h,col*w:(col+1)*w]
            b=reference[:,col*w:(col+1)*w]
            # Compare artwork pixels, excluding the flat paper visible through the alpha.
            # A one-pixel Gaussian accounts for normal compositor and Core Graphics antialiasing.
            bg=np.median(b[:6],axis=(0,1))
            ink=np.maximum(np.max(abs(b-bg),axis=2),np.max(abs(a-bg),axis=2))>20
            aa=cv2.GaussianBlur(a.astype(np.float32),(3,3),.65)
            bb=cv2.GaussianBlur(b.astype(np.float32),(3,3),.65)
            delta=abs(aa-bb)
            mean=float(delta[ink].mean());miss=float((delta.max(axis=2)[ink]>38).mean())
            sample=dict(state=state,pose=col,armOnly=col in (2,3),meanChannelError=round(mean,3),
                        fractionAbove38=round(miss,5),artPixels=int(ink.sum()))
            samples.append(sample)
            if sample["artPixels"]<400 or mean>10 or miss>.10:
                failed.append((role,sample))
    result["roles"][role]=samples
    # Hit testing runs in design coordinates with a top-left origin. Compare it
    # independently with the visible pixels from each arms-only WindowServer tile.
    for col in (2,3):
        mask=np.asarray(Image.open(args.screenshots/f"{role}-{col}.pgm"))>128
        states={state:hit_overlap(image[row*h:(row+1)*h,col*w:(col+1)*w],mask)
                for row,state in enumerate(("held","runningKeyframe"))}
        precision=min(v["visibleMatch"] for v in states.values())
        recall=min(v["coverage"] for v in states.values())
        result.setdefault("hitRegions",{}).setdefault(role,[]).append(dict(
            pose=col,visibleMatch=precision,coverage=recall,states=states,targetPixels=int(mask.sum())))
        if min(precision,recall)<.985:failed.append((role,"hit region",col,precision,recall))
result["passed"]=not failed
result["comparisons"]=sum(len(v) for v in result["roles"].values())
result["armOnlyComparisons"]=sum(s["armOnly"] for v in result["roles"].values() for s in v)
args.output.write_text(json.dumps(result,indent=2)+"\n")
if failed:
    raise SystemExit("Window and reference differ: "+str(failed[:4]))
print(result["comparisons"],"actual WindowServer comparisons passed")
