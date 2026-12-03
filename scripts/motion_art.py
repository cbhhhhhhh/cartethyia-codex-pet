"""Register transparent puppet components and pack original, rigid painted parts at retina resolution."""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from motion_arms import add_arms

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("cartethyia","lily","phrolova","phoebe","denia","shorekeeper","sigrika")
PROPS = json.loads((ROOT/"art/motion/props.json").read_text())
# Neck height sets each existing character's head/body proportion at the 288 × 312 design size.
# neck, crown, hem, shoulder half-span, rear hair bottom, head-pivot x, torso collar x, movement accent
MODELS={
    "cartethyia":(143,43,244,17,245,.50,.5,1.0),
    "lily":(158,42,249,16,243,.50,.5,.83),
    "phrolova":(145,45,242,17,225,.50,.50,.86),
    "phoebe":(157,32,245,17,230,.50,.50,1.06),
    "denia":(146,35,240,17,241,.50,.5,.97),
    "shorekeeper":(153,39,246,16,246,.50,.50,.82),
    "sigrika":(153,38,245,17,244,.50,.50,1.10),
}

LEG_MARKS = {
    "cartethyia": (.49,.84), "lily": (.48,.84), "phrolova": (.48,.84),
    "phoebe": (.47,.85), "denia": (.49,.84), "shorekeeper": (.47,.85),
    "sigrika": (.48,.83),
}

def clean(im):
    a=np.array(im.convert("RGBA"));alpha=a[:,:,3].astype(float)
    # Two painted object sheets have a translucent atmospheric matte. Sample the empty edges,
    # leaving clean role plates and fine transparent veil highlights on their original alpha scale.
    edges=np.concatenate((alpha[:10].ravel(),alpha[-10:].ravel(),alpha[:,:10].ravel(),alpha[:,-10:].ravel()))
    floor=min(200,max(145,np.percentile(edges,95)+35)) if np.median(edges)>12 else 7
    a[:,:,3]=np.uint8(np.clip((alpha-floor)*255/(251-floor),0,255))
    a[a[:,:,3]==0,:3]=0
    return Image.fromarray(a)

def grid(image,cols,rows):
    im=clean(image);a=np.array(im);h,w=a.shape[:2]
    _,labels,stats,centres=cv2.connectedComponentsWithStats(np.uint8(a[:,:,3]>22),8)
    buckets=[[] for _ in range(cols*rows)]
    for j in range(1,len(stats)):
        if stats[j,4]<12:continue
        x,y,bw,bh,_=stats[j]
        col=min(cols-1,int((x+bw/2)*cols/w));row=min(rows-1,int((y+bh/2)*rows/h))
        buckets[row*cols+col].append(j)
    result=[]
    for bi,ids in enumerate(buckets):
        if not ids:raise ValueError(f"Missing image cell {bi} in {cols}x{rows}")
        largest=max(stats[i,4] for i in ids)
        ids=[i for i in ids if stats[i,4]>max(10,largest*.001)]
        mask=cv2.dilate(np.uint8(np.isin(labels,ids)),np.ones((5,5),np.uint8))
        cell=a.copy();cell[:,:,3]*=mask
        out=Image.fromarray(cell);bounds=out.getchannel("A").getbbox()
        result.append(out.crop(bounds))
    return result

def legs(image):
    a=np.array(image.getchannel("A"));w=image.width
    lo,hi=int(w*.31),int(w*.69)
    count=(a>32).sum(axis=0)
    candidates=np.nonzero(count[lo:hi]<=count[lo:hi].min()+1)[0]+lo
    mid=int(candidates[np.argmin(abs(candidates-w/2))])
    edges=(0,mid,w)
    return [im.crop(im.getchannel("A").getbbox()) for i in range(2) for im in [image.crop((edges[i],0,edges[i+1],image.height))]]

def axis(im,level):
    a=np.array(im.getchannel("A"));y=int((im.height-1)*level)
    band=a[max(0,y-2):y+3].mean(axis=0);x=np.flatnonzero(band>48)
    return [float(x.mean())/im.width if len(x) else .5,level]

def leg_segments(im,role,hip):
    """Cut one continuous painting at the actual knee and ankle, retaining overlap."""
    knee_level,ankle_level=LEG_MARKS[role]
    def mark(level):
        x,y=axis(im,level)
        return np.array([x*im.width,y*im.height])
    top,knee,ankle=map(mark,(.09,knee_level,ankle_level))
    ys,xs=np.nonzero(np.array(im.getchannel("A"))>48)
    scale=(294-hip+2.4)/(float(ys.max())+.5-top[1])
    # The overlap is round on both sides of a joint and uses the source pixels.
    yy,xx=np.mgrid[:im.height,:im.width]
    def piece(proximal,distal,anchor,angle):
        alpha=np.array(im.getchannel("A"))
        for point,sign in [(proximal,-1),(distal,1)]:
            if point is None:continue
            dy=(yy+.5-point[1])*sign
            band=np.flatnonzero(alpha[min(im.height-1,int(point[1]))]>48)
            radius=max(2,(band[-1]-band[0]+1)*.48)
            dist=np.hypot(xx+.5-point[0],dy)
            coverage=np.where(dy<=0,1,np.clip(radius+.5-dist,0,1))
            alpha=np.rint(alpha*coverage).astype(np.uint8)
        im2=im.copy();im2.putalpha(Image.fromarray(alpha))
        l,t,r,b=im2.getchannel("A").getbbox()
        return im2.crop((l,t,r,b)),dict(size=[(r-l)*scale,(b-t)*scale],
            pivot=[float((anchor[0]-l)/(r-l)),float((anchor[1]-t)/(b-t))],artAngle=angle)
    thigh=knee-top;shin=ankle-knee
    slope=lambda v:float(np.degrees(np.arctan2(v[0],v[1])))
    # The toe points straight ahead in front view, even if the source boot was
    # painted on a slight diagonal. Calibrate from the actual forefoot pixels.
    toe_band=ys>=ys.max()-max(2,im.height*.045)
    toe=np.array([xs[toe_band].mean()+.5,ys[toe_band].mean()+.5])
    foot_angle=slope(toe-ankle)
    pieces=[piece(None,knee,knee,slope(thigh)),
            piece(knee,ankle,knee,slope(shin)),
            piece(ankle,None,ankle,foot_angle)]
    # Support polygon in ankle-local design coordinates. The foot rolls around
    # its actual sole while planted, irrespective of the shape of the shoe.
    mask=np.array(pieces[-1][0].getchannel("A"))>48
    fy,fx=np.nonzero(mask)
    spec=pieces[-1][1];dims=np.array(pieces[-1][0].size)
    hull=cv2.convexHull(np.stack([fx,fy],axis=1).astype(np.int32))
    hull=cv2.approxPolyDP(hull,im.height*.003,True).reshape((-1,2))
    a=np.radians(foot_angle)
    transform=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
    sole=(((hull+.5-np.array(spec["pivot"])*dims)*scale)@transform.T).round(4).tolist()
    return pieces,dict(thigh=round(float(np.linalg.norm(thigh))*scale,5),
                       shin=round(float(np.linalg.norm(shin))*scale,5),sole=sole)

def atlas(items,path,width=1024):
    items=sorted(items.items(),key=lambda pair:(-pair[1].height,pair[0]))
    x=y=row=0;rects={}
    for name,im in items:
        if im.width+4>width:raise ValueError(name)
        if x+im.width+4>width:x=0;y+=row;row=0
        rects[name]=[x+2,y+2,im.width,im.height];x+=im.width+4;row=max(row,im.height+4)
    out=Image.new("RGBA",(width,y+row))
    for name,im in items:out.paste(im,tuple(rects[name][:2]))
    out.save(path,lossless=True,method=4)
    return rects

def resized(im,limit):
    im=im.copy();im.thumbnail((limit,limit),Image.Resampling.LANCZOS);return im

def extract_heads(src):
    (src.parent/"input").mkdir(parents=True,exist_ok=True)
    for role in ROLES:
        f=src/(role+"-plates.png")
        if f.is_file():
            head=grid(Image.open(f),2,2)[0]
            head=resized(head,460); head.save(src.parent/"input"/(role+"-head.png"))

def props(src):
    layers={}
    for i,page in enumerate(PROPS):
        cells=grid(Image.open(src/f"props-{i:02d}.png"),4,4)
        for entry,im in zip(page,cells):
            layers[entry["id"]]=resized(im,188)
    # Verified full-length violin and bow from the approved action.
    prior=ROOT/"art/motion/reference"
    for key,file in (("violin","violin"),("fiddlebow","bow")):
        layers[key]=resized(Image.open(prior/(file+".png")),380)
    return layers

def packdir(role):
    return ROOT/("art/pets" if role in ROLES[:2] else "characters/packs")/role

def create(role,src,properties,output=None):
    base=packdir(role);dest=(output/role if output else base)/"motion";dest.mkdir(parents=True,exist_ok=True)
    head,hair,body,bothLegs=grid(Image.open(src/(role+"-plates.png")),2,2)
    legA,legB=legs(bothLegs)
    neck,crown,hem,span,hair_end,head_centre,torso_centre,accent=MODELS[role]
    hip=hem-23
    upper=round((hip-neck)*.445,2);lower=upper*.96
    leg=(294-(hip+1))*.515
    parts={};spec={}
    def add(name,im,desc):
        parts[name]=resized(im,max(72,min(480,round(max(desc["size"])*3))))
        spec[name]=desc
    def solid(name,im,height,pivot):
        add(name,im,dict(size=[height*im.width/im.height,height],pivot=pivot,artAngle=0))
    solid("head",head,(neck-crown)/.95,[head_centre,.94])
    # Rear hair hangs from behind the ears. Placing a bare scalp or the top of a split
    # veil at the tip of the hat would expose it against the background during a head tilt.
    rear_top=crown+(42 if role=="shorekeeper" else 27 if role in ("sigrika","cartethyia","phoebe") else 19)
    solid("hair",hair,hair_end-rear_top,[.50,(neck-rear_top)/(hair_end-rear_top)])
    solid("body",body,hem-neck+4,[torso_centre,(hip-neck+4)/(hem-neck+4)])
    # Bring the original neckline, scarf or cape over the shoulder insertion.
    # This is clothing from the torso, registered at the shoulder even as the arm turns.
    bw,bh=spec["body"]["size"]
    original=parts["body"]
    for side in range(2):
        shoulder=(1 if side else -1)*span
        radius=20
        scale=3
        yy,xx=np.mgrid[:radius*2*scale,:radius*2*scale].astype(np.float32)
        x=(xx+.5)/scale-radius;y=(yy+.5)/scale-radius
        mx=(.5+(x+shoulder)/bw)*original.width-.5
        my=(y+13)/bh*original.height-.5
        fresh=cv2.remap(np.array(original),mx,my,cv2.INTER_LINEAR)
        dist=np.hypot(x/(radius*.96),(y+3)/radius)
        a=np.clip((1-dist)/.28,0,1)
        fresh[:,:,3]=np.rint(fresh[:,:,3]*a*a*(3-2*a)).astype(np.uint8)
        add("yoke"+str(side),Image.fromarray(fresh),dict(size=[radius*2,radius*2],pivot=[.5,.5],artAngle=0))
    chains=[]
    for side,img in enumerate((legA,legB)):
        pieces,chain=leg_segments(img,role,hip)
        chains.append(chain)
        for name,(cut,desc) in zip(("thigh","shin","foot"),pieces):
            add(name+str(side),cut,desc)
    # For a wink and a blink only registered eye regions are replaced in the common head cell.
    from motion_eyes import expression_strip
    faces=expression_strip(role,parts["head"],src)
    faces.save(dest/"eyes.webp",lossless=True,method=4)
    rects=atlas(parts,dest/"body.webp")
    for name in spec:spec[name]["rect"]=rects[name]
    arm_cels=add_arms(role,upper,lower,dest,spec)
    items=json.loads((base/"repertoire.json").read_text())
    rows=(ROOT/"art/motion/scores"/(role+".txt")).read_text().splitlines()
    scores={}
    for row in rows:
        title,separator,token=row.partition("\t")
        if not separator or not token or title in scores:
            raise ValueError(f"Invalid or duplicate action score in {role}: {title}")
        scores[title]=token
    if set(scores)!={entry["title"] for entry in items}:
        raise ValueError(f"Named action scores and repertoire differ for {role}")
    clips=json.loads((base/"pet-plus.json").read_text())["clips"]
    actions={};need=set()
    for i,entry in enumerate(items):
        token=scores[entry["title"]]
        method,_,ids=token.partition(":");method,_,style=method.partition("/")
        objects=ids.split("+") if ids else []
        if set(objects)-properties.keys():raise ValueError((entry,objects))
        need.update(objects);clip=clips[entry["title"]]
        duration=len(clip["timeline"])/clip["fps"]
        actions[entry["title"]]=dict(gesture=method,style=style,props=objects,seconds=duration,ordinal=i)
    base_moves={"idle":"breathe","running-right":"runR","running-left":"runL","waving":"wave","jumping":"leap","failed":"sigh","waiting":"think","running":"type","review":"read"}
    for i,(key,gesture) in enumerate(base_moves.items()):
        actions["@"+key]=dict(gesture=gesture,style="base",props=[],seconds=5.6 if i==0 else 3.4,ordinal=-i-1)
    system=json.loads((ROOT/"art/motion/system.json").read_text())
    for i,(key,token) in enumerate(system.items()):
        verb,_,objects=token.partition(":");objects=objects.split("+") if objects else []
        need.update(objects)
        actions["@"+key]=dict(gesture=verb,style="",props=objects,seconds=3.8,ordinal=200+i)
    used={n:properties[n] for n in sorted(need)};pr=atlas(used,dest/"props.webp")
    config=dict(version=1,canvas=[288,312],role=role,neck=neck,hip=hip,span=span,upper=upper,lower=lower,leg=leg,
                accent=accent,headCells=12,integratedArms=True,armCels=arm_cels,legs=chains,parts=spec,objects=pr,actions=actions)
    (dest/"rig.json").write_text(json.dumps(config,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n")
    return config

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("--heads",action="store_true");p.add_argument("--role",choices=ROLES);p.add_argument("--output",type=Path,help="Rebuild in an independent directory");a=p.parse_args()
    if a.heads:extract_heads(a.source)
    else:
        objects=props(a.source)
        for role in [a.role] if a.role else ROLES:
            c=create(role,a.source,objects,a.output);print(role,len(c["actions"]),len(c["objects"]))
