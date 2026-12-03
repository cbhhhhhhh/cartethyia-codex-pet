"""Bake seamless shoulder-to-fingertip cels from a single painting per outfit and side."""
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

STEP = 1.5
LIMIT = 147
COLUMNS = 16
SCALE = 2
ANGLES = np.arange(-LIMIT, LIMIT + STEP / 2, STEP)
MASTER_DIR = Path(__file__).resolve().parents[1] / "art/motion/arms"


def read_master(role, side):
    return Image.open(MASTER_DIR / f"{role}-{side}.png").convert("RGBA")


def centre_at(alpha, fraction):
    height = alpha.shape[0]
    row = round((height - 1) * fraction)
    band = alpha[max(0, row-2):row+3].mean(axis=0)
    inside = np.flatnonzero(band > 110)
    if not len(inside):
        raise ValueError("No ink at the arm landmark")
    return (float(inside[0]+inside[-1])/2, float(row))


def drawing_coordinates(image, upper, lower, landmarks):
    alpha = np.array(image.getchannel("A"))
    # Map the shoulder, elbow, wrist and palm to the centre of their own artwork.
    # The fingertips below the grip and the fabric above the shoulder retain their full extent.
    locations = [centre_at(alpha, y) for y in landmarks]
    solid = cv2.distanceTransform((alpha > 205).astype(np.uint8), cv2.DIST_L2, 5)
    gx, gy = locations[-1]
    band = solid[int(gy)]
    candidates = np.flatnonzero(band >= max(2, band.max()*.74))
    locations[-1] = (float(candidates[np.argmin(abs(candidates-gx))]), gy)
    ys = np.array([p[1] for p in locations], dtype=float)
    xs = np.array([p[0] for p in locations], dtype=float)
    knots = np.array([0., upper, upper+lower, upper+lower+8.])
    px = (ys[-1]-ys[0])/knots[-1]
    scale_y = np.diff(ys)/np.diff(knots)
    def source(x, y):
        interval = np.searchsorted(knots[1:-1], y)
        v = ys[interval]+(y-knots[interval])*scale_y[interval]
        mid = np.interp(v,ys,xs)
        return (mid+x*px).astype(np.float32), v.astype(np.float32)
    rgba=np.array(image,dtype=np.float32)/255
    rgba[...,:3]*=rgba[...,3:4]
    return source, rgba


def bend_cel(source, rgba, upper, lower, angle, x, y):
    # Use the shoulder-to-grasp chord as the local vertical. The straight shaft
    # of the forearm, its cuff and every finger preserve one orientation.
    b = math.radians(angle)
    dx,dy=-math.sin(b),math.cos(b)
    chord=math.atan2(-dx*(lower+8),upper+dy*(lower+8))
    co,si=math.cos(chord),math.sin(chord)
    shifted=x+upper*si*.5
    wx,wy=shifted*co-y*si,shifted*si+y*co
    # Project the output sample onto the continuous shoulder/elbow/hand arc.
    # The middle curve is tangent to both straight portions at its endpoints.
    radius=upper*.34
    base=upper-radius
    y0=np.minimum(wy,base)
    best=(wx**2+(wy-y0)**2)
    across,along=wx.copy(),y0.copy()
    qx,qy=wx,wy-base
    ax,ay=radius*dx,radius*(dy-1)
    bx,by=0.,2*radius
    # For a tightly folded elbow the seed on the chord beats a vertical seed.
    ex,ey=ax+bx,ay+by
    t=np.clip((qx*ex+qy*ey)/max(.001,ex*ex+ey*ey),0,1)
    for _ in range(5):
        cx,cy=ax*t*t+bx*t,ay*t*t+by*t
        tx,ty=2*ax*t+bx,2*ay*t+by
        den=np.maximum(.01,tx*tx+ty*ty+(cx-qx)*2*ax+(cy-qy)*2*ay)
        t=np.clip(t-((cx-qx)*tx+(cy-qy)*ty)/den,0,1)
    rx,ry=qx-(ax*t*t+bx*t),qy-(ay*t*t+by*t)
    tx,ty=2*ax*t+bx,2*ay*t+by
    norm=np.maximum(.001,np.hypot(tx,ty))
    d=rx*rx+ry*ry
    choose=d<best
    across=np.where(choose,(rx*ty-ry*tx)/norm,across)
    along=np.where(choose,base+2*radius*t,along)
    best=np.minimum(best,d)
    qx,qy=wx,wy-upper
    step=np.maximum(radius,qx*dx+qy*dy)
    rx,ry=qx-step*dx,qy-step*dy
    choose=rx*rx+ry*ry<=best
    across=np.where(choose,rx*dy-ry*dx,across)
    along=np.where(choose,upper+step,along)
    mx,my=source(across,along)
    pixels=cv2.remap(rgba,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    alpha=pixels[...,3:4]
    # Decode once from the original painting. No frame is synthesized from its predecessor.
    pixels[...,:3]=np.divide(pixels[...,:3],alpha,out=np.zeros_like(pixels[...,:3]),where=alpha>0)
    return Image.fromarray(np.rint(np.clip(pixels,0,1)*255).astype(np.uint8))


def paint_arm(role, side, upper, lower, destination):
    landmarks=json.loads((MASTER_DIR/"landmarks.json").read_text())[role][side]
    image=read_master(role,side)
    source,rgba=drawing_coordinates(image,upper,lower,landmarks)
    # A generously padded intermediate centred on the shoulder is trimmed once
    # across the entire atlas. This keeps the registration identical between cels.
    left,top=-55.,-20.
    w,h=round(110*SCALE),math.ceil((upper+lower+58)*SCALE)
    yy,xx=np.mgrid[:h,:w].astype(np.float32)
    x,y=(xx+.5)/SCALE+left,(yy+.5)/SCALE+top
    cels=[bend_cel(source,rgba,upper,lower,b,x,y) for b in ANGLES]
    boxes=[c.getchannel("A").getbbox() for c in cels]
    l,t=min(b[0] for b in boxes)-2,min(b[1] for b in boxes)-2
    r,b=max(q[2] for q in boxes)+2,max(q[3] for q in boxes)+2
    if min(l,t)<0 or r>w or b>h:
        raise ValueError(f"Arm outside paint surface: {role}/{side} {l,t,r,b}")
    cw,ch=r-l,b-t
    rows=math.ceil(len(cels)/COLUMNS)
    sheet=Image.new("RGBA",(cw*COLUMNS,ch*rows))
    if sheet.width*sheet.height>8_388_608:
        raise ValueError(f"Arm atlas exceeds the character pack pixel budget: {sheet.size}")
    for i,cel in enumerate(cels):
        sheet.paste(cel.crop((l,t,r,b)),(cw*(i%COLUMNS),ch*(i//COLUMNS)))
    sheet.save(destination,lossless=True,method=4)
    return dict(size=[cw/SCALE,ch/SCALE],pivot=[(-left*SCALE-l)/cw,(-top*SCALE-t)/ch],
                artAngle=0,rect=[0,0,cw,ch])


def add_arms(role, upper, lower, destination, parts):
    for side in range(2):
        name="arm"+str(side)
        parts[name]=paint_arm(role,side,upper,lower,destination/(name+".webp"))
    return dict(step=STEP,limit=LIMIT,columns=COLUMNS,count=len(ANGLES))
