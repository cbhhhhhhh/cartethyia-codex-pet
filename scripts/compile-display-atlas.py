"""Rebuild Retina artwork from Cartethyia's original cyan-background pose strips.

Pass the original PNG strip files. The legacy Codex atlas supplies registration
and remains the source of truth for any pose that does not match its master.
"""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "art/pets/cartethyia"
W, H = 192, 208


def cut(path):
    rgb = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    r,g,b = rgb.transpose(2,0,1)
    chroma = np.minimum(g,b)-r
    # Remove only cyan connected to the outside, including spaces between limbs.
    alpha = np.clip((160-chroma)/120,0,1)
    color = np.median(rgb[:4],axis=(0,1))
    unmatte = (rgb-color*(1-alpha[:,:,None]))/np.maximum(alpha[:,:,None],1/255)
    rgba = np.dstack((np.clip(unmatte,0,255),np.round(255*alpha))).astype(np.uint8)
    n,labels,stats,_ = cv2.connectedComponentsWithStats((alpha>.22).astype(np.uint8))
    poses=[]
    for i in range(1,n):
        x,y,w,h,area=stats[i]
        if h<rgb.shape[0]*.25 or area<1800:
            continue
        matte=cv2.dilate((labels[y:y+h,x:x+w]==i).astype(np.uint8),np.ones((3,3),np.uint8))
        tile=rgba[y:y+h,x:x+w].copy()
        tile[:,:,3]*=matte
        poses.append(Image.fromarray(tile))
    return poses


def samples(im):
    thumb=im.resize((44,64),Image.Resampling.LANCZOS)
    pix=np.asarray(thumb).astype(np.float32)
    return pix[:,:,:3]*pix[:,:,3:4]/255+160*(1-pix[:,:,3:4]/255)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("strips",type=Path,nargs="+")
    args=parser.parse_args()
    poses=[im for path in args.strips for im in cut(path)]
    poses+=list(map(ImageOps.mirror,poses))
    if not poses: raise ValueError("No opaque poses in supplied strips")
    thumbs=np.stack([samples(im) for im in poses])
    original=BASE/"spritesheet.webp"
    atlas=Image.open(original).convert("RGBA")
    result=Image.new("RGBA",(atlas.width*2,atlas.height*2))
    matches=0
    for y in range(atlas.height//H):
        for x in range(atlas.width//W):
            cell=atlas.crop((x*W,y*H,(x+1)*W,(y+1)*H))
            bbox=cell.getchannel("A").point(lambda a:255 if a>30 else 0).getbbox()
            if not bbox:continue
            body=cell.crop(bbox)
            diff=np.abs(thumbs-samples(body)).mean(axis=(1,2,3))
            k=int(np.argmin(diff))
            hi=cell.resize((2*W,2*H),Image.Resampling.LANCZOS)
            if diff[k]<10:
                a,b,c,d=bbox
                hi=Image.new("RGBA",hi.size)
                hi.paste(poses[k].resize(((c-a)*2,(d-b)*2),Image.Resampling.LANCZOS),(a*2,b*2))
                matches+=1
            colors=hi.convert("RGB").filter(ImageFilter.UnsharpMask(1.1,85,3))
            result.paste(Image.merge("RGBA",(*colors.split(),hi.getchannel("A"))),(x*W*2,y*H*2))
    tiles=BASE/"display"
    tiles.mkdir(exist_ok=True)
    for row in range(atlas.height//H):
        for col in range(8):
            tile=result.crop((col*2*W,row*2*H,(col+1)*2*W,(row+1)*2*H))
            if tile.getchannel("A").getbbox():
                tile.save(tiles/f"{row}-{col}.webp",quality=96,method=5,alpha_quality=100)
    pet=json.loads((BASE/"pet.json").read_text())
    pet.pop("displaySheet",None)
    pet.update(displayTiles="display",displayBaseSHA256=hashlib.sha256(original.read_bytes()).hexdigest())
    (BASE/"pet.json").write_text(json.dumps(pet,ensure_ascii=False,indent=2)+"\n")
    print(f"{matches} registered source matches, {result.width} × {result.height}")


if __name__=="__main__":
    main()
