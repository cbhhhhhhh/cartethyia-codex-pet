"""Measure opacity at the physical contacts on the shipped Retina textures."""
import argparse
import json
import math
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1]
roles = ("cartethyia", "lily", "phrolova", "phoebe", "denia", "shorekeeper", "sigrika")

def check_arm(rig, folder, side):
    grid=rig["armCels"]
    name="arm"+str(side)
    part=rig["parts"][name]
    sheet=np.asarray(Image.open(folder/(name+".webp")).getchannel("A"))
    cols=grid["columns"]
    cw,ch=part["rect"][2:]
    upper,lower=rig["upper"],rig["lower"]
    pivot=np.array(part["pivot"])*[cw,ch]
    pixels=np.array([cw,ch])/part["size"]
    lowest,smallest_palm=255,255
    for i in range(grid["count"]):
        iy,ix=divmod(i,cols)
        cel=sheet[iy*ch:(iy+1)*ch,ix*cw:(ix+1)*cw]
        _,labels=cv2.connectedComponents((cel>130).astype(np.uint8),8)
        bend=math.radians(i*grid["step"]-grid["limit"])
        chord=math.atan2((lower+8)*math.sin(bend),upper+(lower+8)*math.cos(bend))
        dx,dy=-math.sin(bend),math.cos(bend)
        # Probe the actual piece of cloth and skin from the shoulder to the grasp,
        # including the inner bend. All 33 sites must lie on the same island of ink.
        island=None
        for t in np.linspace(0,upper+lower+8,33):
            radius=upper*.34
            if t<=upper-radius:
                x,y=0,t
            elif t>=upper+radius:
                x,y=(t-upper)*dx,upper+(t-upper)*dy
            else:
                k=(t-upper+radius)/(2*radius)
                x=k*k*radius*dx
                y=(1-k)**2*(upper-radius)+2*(1-k)*k*upper+k*k*(upper+radius*dy)
            u=x*math.cos(chord)+y*math.sin(chord)-upper*math.sin(chord)*.5
            v=-x*math.sin(chord)+y*math.cos(chord)
            col,row=np.floor(pivot+np.array([u,v])*pixels).astype(int)
            assert 0<row<ch-1 and 0<col<cw-1,(folder,name,i,"outside atlas")
            label=labels[row,col]
            ink=int(cel[row,col])
            if not label or (island is not None and island!=label) or ink<220:
                raise ValueError(f"{folder.parent.name}/{name}: arm breaks at {t:.2f} in cel {i}; alpha {ink}")
            island=label;lowest=min(lowest,ink)
        smallest_palm=min(smallest_palm,int(cel[row-1:row+2,col-1:col+2].min()))
        if np.any(cel[[0,-1],:]>8) or np.any(cel[:,[0,-1]]>8):
            raise ValueError(f"{name}: cropped artwork in cel {i}")
    assert smallest_palm>=180,(name,smallest_palm)
    return {"wholeIllustrationCels": grid["count"],"connectedSitesPerCel":33,
            "minimumCentreAlpha":lowest,"minimumGraspPatchAlpha":smallest_palm}

def check_character(role):
    folder = root / ("art/pets" if role in roles[:2] else "characters/packs") / role / "motion"
    rig = json.loads((folder / "rig.json").read_text())
    atlas = Image.open(folder / "body.webp").getchannel("A")
    contacts = {}
    for name, part in rig["parts"].items():
        if name in ("arm0","arm1"):
            contacts[name]=check_arm(rig,folder,int(name[-1]))
            continue
        if name in ("hair", "head", "body","yoke0","yoke1"):
            continue
        kind, side = name[:-1], int(name[-1])
        length = {"shin": rig["legs"][side]["shin"], "foot": 0, "thigh": 0}[kind]
        x, y, width, height = part["rect"]
        pw, ph = part["size"]
        px, py = part["pivot"]
        angle = math.radians(part["artAngle"])
        crop=atlas.crop((x,y,x+width,y+height))
        mask=(np.array(crop)>120).astype(np.uint8)
        sites=[("joint",0)]
        if length:sites.append(("end",length))
        for end, reach in sites:
            u = px + math.sin(angle) * reach / pw
            v = py + math.cos(angle) * reach / ph
            centre = atlas.getpixel((x+int(u*width), y+int(v*height)))
            ring = []
            for k in range(16):
                theta = math.tau*k/16
                col = x + math.floor((u+math.cos(theta)/pw)*width)
                row = y + math.floor((v+math.sin(theta)/ph)*height)
                ring.append(atlas.getpixel((col,row)))
            if centre < 225 or min(ring) < 180:
                raise ValueError(f"{role}/{name}/{end} has a transparent joint contact")
            contacts[name+"/"+end] = {"centreAlpha": centre, "minimumAlphaAtOneDesignPixel": min(ring)}
        if kind=="foot":
            rows,cols=np.nonzero(mask)
            low=rows>=rows.max()-max(2,height*.21)
            dx=((cols[low].mean()+.5)/width-px)*pw
            dy=((rows[low].mean()+.5)/height-py)*ph
            tilt=math.degrees(math.atan2(dx,dy))-part["artAngle"]
            if abs(tilt)>3:
                raise ValueError(f"{role}/{name} has an outward forefoot ({tilt:.2f} degrees)")
            contacts[name+"/toe"]={"paintedAxisDegreesFromForward":round(tilt,3)}
    return contacts

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    result = {role: check_character(role) for role in roles}
    if args.output:
        args.output.write_text(json.dumps(result, indent=2)+"\n")
    print(sum(len(v) for v in result.values()), "texture contact regions across seven characters")
