"""Build the shipped high-resolution clips from Cartethyia's original four-pose pages.

The application ships the finished media. Authoring takes page-00.png … page-27.png
and the refine-N.png pages referenced by art/performance-refinements.json.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / "art/pets/cartethyia/repertoire.json").read_text())
ORDER = [11, 19, 37, 72] + [i for i in range(len(CATALOG)) if i not in (11, 19, 37, 72)]
WIDTH, HEIGHT = 288, 312
FEET, STANDING_HEIGHT = 298, 255
FPS = 12
cv2.setNumThreads(1)


def dividers(alpha, axis):
    length = alpha.shape[axis]
    density = (alpha > 70).sum(axis=1-axis)
    edges = [0]
    for index in range(1, 4):
        point = index * length // 4
        radius = int(length * .043)
        lo, hi = point-radius, point+radius
        costs = density[lo:hi] + np.abs(np.arange(lo, hi)-point) * .08
        edges.append(lo + int(np.argmin(costs)))
    return edges + [length]


def extract(tile):
    tile = tile.copy()
    alpha = tile[:, :, 3]
    mask = (alpha > 24).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    keep = np.zeros(n, dtype=np.uint8)
    for idx in range(1, n):
        x,y,w,h,area = stats[idx]
        border = x == 0 or y == 0 or x+w == tile.shape[1] or y+h == tile.shape[0]
        if area >= 14 and not (border and area < 330 and min(w,h) < 12):
            keep[idx] = 1
    support = cv2.dilate(keep[labels], np.ones((3,3), np.uint8))
    alpha[:] = np.where(support, np.maximum(alpha.astype(float)-5,0)*255/248, 0).clip(0,255).astype(np.uint8)
    box = Image.fromarray(alpha).getbbox()
    if not box:
        raise ValueError("Empty key pose")
    return Image.fromarray(tile).crop(box)


def clear_exterior(sheet):
    border = np.concatenate([sheet[0],sheet[-1],sheet[:,0],sheet[:,-1]])
    if np.median(border[:,3]) >= 32 and np.min(np.median(border[:,:3],axis=0)) >= 242:
        light = ((sheet[:,:,:3].min(2) >= 237) & (sheet[:,:,3] < 247)).astype(np.uint8)
        _, labels = cv2.connectedComponents(light)
        edges = set(np.concatenate([labels[0],labels[-1],labels[:,0],labels[:,-1]])) - {0}
        sheet[np.isin(labels,list(edges))] = 0
    return sheet


def align(poses):
    # Reference the standing pose and the same floor as the 192×208 base sprite.
    # Keep a single camera scale within a clip (props, sitting and jumping can move).
    scale = min(STANDING_HEIGHT/poses[0].height, (WIDTH-8)/max(p.width for p in poses),
                (FEET-2)/max(p.height for p in poses))
    frames = []
    for pose in poses:
        size = (max(1,round(pose.width*scale)), max(1,round(pose.height*scale)))
        pose = pose.resize(size,Image.Resampling.LANCZOS)
        colors = pose.convert("RGB").filter(ImageFilter.UnsharpMask(1,90,3))
        pose = Image.merge("RGBA",(*colors.split(),pose.getchannel("A")))
        frame = Image.new("RGBA",(WIDTH,HEIGHT))
        frame.paste(pose,((WIDTH-pose.width)//2,FEET-pose.height))
        frames.append(np.asarray(frame))
    return frames


def between(first, second, steps):
    # Draw intermediates from the nearest authored pose. Double exposure of eyes,
    # fingers and outlines was visible in the old cross-dissolve interpolator.
    def guide(rgba):
        a = rgba[:,:,3:4].astype(np.float32)/255
        return cv2.cvtColor((rgba[:,:,:3]*a + 185*(1-a)).astype(np.uint8),cv2.COLOR_RGB2GRAY)
    a,b = guide(first),guide(second)
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    forward,backward = flow.calc(a,b,None),flow.calc(b,a,None)
    yy,xx = np.mgrid[:HEIGHT,:WIDTH].astype(np.float32)
    for k in range(1,steps+1):
        t = k/steps
        if k == steps:
            yield Image.fromarray(second)
            continue
        source, field, u = (first,forward,t) if t < .5 else (second,backward,1-t)
        inp = Image.fromarray(source).convert("RGBa")
        warped = cv2.remap(np.asarray(inp),xx-u*field[:,:,0],yy-u*field[:,:,1],cv2.INTER_CUBIC)
        yield Image.fromarray(warped,mode="RGBa").convert("RGBA")


def clip(poses,path):
    keys = align(poses)
    frames = [Image.fromarray(keys[0])]
    for a,b,n in zip(keys,keys[1:],(7,8,8)):
        frames.extend(between(a,b,n))
    strip = Image.new("RGBA",(WIDTH*len(frames),HEIGHT))
    for i,frame in enumerate(frames):
        strip.paste(frame,(i*WIDTH,0))
    strip.save(path,"WEBP",quality=96,method=4,alpha_quality=100)


def choreography(group,title):
    # The beat numbers refer to the four authored key poses in a 24-cell strip.
    if group in ("触碰","拖动","转向","星囊") or title == "提裙行骑士礼":
        beats = [(0,1),(7,4),(15,5),(23,5),(23,2),(0,7)]
    elif group == "睡觉" or title in ("靠着围巾小睡","在棋盘上落子","把完成的记录归档"):
        beats = [(0,1),(7,12),(15,14),(15,17),(23,14),(20,12),(23,12),(19,12),(23,12),(7,14),(0,10)]
    elif title in ("拉一段小提琴","城堡里的圆舞曲","吹响旅人的短笛","在锅边涮菜","玩转小魔方","转动小魔方","看木陀螺转呀转"):
        beats = [(0,1),(7,10),(15,11)] + [(23,10),(9,13),(19,9),(12,9)]*3 + [(23,11),(15,10),(7,10),(0,10)]
    elif group in ("节令","餐桌","玩耍"):
        beats = [(0,1),(7,8),(7,3),(15,10),(23,9),(12,12),(21,10),(23,5),(7,10),(0,9)]
    elif group in ("工作","碎碎念","生活","聊天"):
        beats = [(0,1),(7,8),(15,9),(20,8),(11,7),(23,10),(23,5),(7,9),(0,8)]
    else:
        beats = [(0,1),(7,6),(15,8),(23,8),(15,7),(0,9)]
    result=[]
    previous=0
    for target,n in beats:
        for i in range(1,n+1):
            t=i/n
            result.append(round(previous+(target-previous)*t*t*(3-2*t)))
        previous=target
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    args=parser.parse_args()
    out=ROOT/"art/pets/cartethyia"
    dest=out/"clips"
    dest.mkdir(parents=True,exist_ok=True)
    index={a["title"]:i for i,a in enumerate(CATALOG)}
    refinements=json.loads((ROOT/"art/performance-refinements.json").read_text())
    pages={i:(f"page-{p:02}.png",row) for p,start in enumerate(range(0,len(ORDER),4)) for row,i in enumerate(ORDER[start:start+4])}
    for p,rows in enumerate(refinements):
        for row,a in enumerate(rows):
            pages[index[a["title"]]]=(f"refine-{p}.png",row)
    cached=None
    data=json.loads((out/"pet-plus.json").read_text())
    for i,(page,row) in sorted(pages.items(),key=lambda item:item[1]):
        if cached!=page:
            sheet=clear_exterior(np.array(Image.open(args.source/page).convert("RGBA")))
            ys=dividers(sheet[:,:,3],0)
            cached=page
        band=sheet[ys[row]:ys[row+1]]
        xs=dividers(band[:,:,3],1)
        entry=CATALOG[i]
        spec=data["clips"][entry["title"]]
        clip([extract(band[:,a:b]) for a,b in zip(xs,xs[1:])],out/spec["file"])
        spec.update(fps=FPS, timeline=choreography(entry["group"],entry["title"]))
    data["version"]=3
    (out/"pet-plus.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")


if __name__=="__main__":
    main()
