"""Pack registered painted lids at six apertures. Only the local eye patch moves; the face is rigid."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

EYES={
 "cartethyia":[(.236,.623,.470,.773),(.581,.623,.805,.773)],
 "lily":[(.298,.594,.502,.790),(.588,.593,.797,.788)],
 "phrolova":[(.573,.568,.824,.751)],
 "phoebe":[(.370,.663,.534,.824),(.606,.659,.754,.818)],
 "denia":[(.230,.644,.447,.798),(.546,.646,.748,.794)],
 "shorekeeper":[(.374,.608,.551,.747),(.615,.609,.817,.746)],
 "sigrika":[(.294,.583,.480,.780),(.590,.585,.760,.766)]
}

def expression_strip(role, head, directory):
    from motion_art import clean
    width,height=head.size
    target=clean(Image.open(directory/(role+"-closed.png")))
    target=target.crop(target.getchannel("A").getbbox()).resize((width,height),Image.Resampling.LANCZOS)
    origin=np.array(head.convert("RGBA"));closed=np.array(target)
    def gray(im):return cv2.cvtColor(im[:,:,:3],cv2.COLOR_RGB2GRAY)
    mask=np.uint8(origin[:,:,3]>220)*255
    boxes=[]
    for x0,y0,x1,y1 in EYES[role]:
        x,y,X,Y=round(x0*width),round(y0*height),round(x1*width),round(y1*height)
        boxes.append((x,y,X,Y));mask[y-2:Y+3,x-2:X+3]=0
    sift=cv2.SIFT_create(contrastThreshold=.012)
    a,d=sift.detectAndCompute(gray(closed),mask); b,e=sift.detectAndCompute(gray(origin),mask)
    if d is None or e is None:raise ValueError("No stable registration features: "+role)
    pairs=cv2.BFMatcher().knnMatch(d,e,k=2);good=[m for m,n in pairs if m.distance<.76*n.distance]
    if len(good)<8:raise ValueError(("Register the expression cel",role,len(good)))
    m,inliers=cv2.estimateAffinePartial2D(np.float32([a[q.queryIdx].pt for q in good]),np.float32([b[q.trainIdx].pt for q in good]),method=cv2.RANSAC,ransacReprojThreshold=3.2)
    if m is None or inliers.sum()<7:raise ValueError(("Failed registration",role))
    closed=cv2.warpAffine(closed,m,(width,height),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
    regions=[]
    for x,y,X,Y in boxes:
        pad=max(2,round(width*.009));x-=pad;X+=pad;y-=pad;Y+=pad
        op=origin[y:Y,x:X];cl=closed[y:Y,x:X];h,w=op.shape[:2];yy,xx=np.mgrid[:h,:w].astype(np.float32)
        # The outer feather lies on still skin. Preserve strand, cheek and eyebrow registration.
        edge=np.minimum(np.minimum(xx,w-1-xx),np.minimum(yy,h-1-yy))
        feather=np.clip(edge/max(1,pad),0,1)[:,:,None]
        go,gc=gray(op),gray(cl)
        ot=[];ct=[];bt=[]
        for i in range(w):
            ink=np.flatnonzero(go[:,i]<102);ink=ink[(ink>h*.10)&(ink<h*.68)]
            lid=np.flatnonzero(gc[:,i]<110);lid=lid[(lid>h*.16)&(lid<h*.86)]
            ot.append(np.percentile(ink,35) if len(ink) else .32*h)
            ct.append(np.median(lid) if len(lid) else .58*h)
            bt.append(.88*h)
        def sm(a):return cv2.GaussianBlur(np.array(a,np.float32)[None,:],(5,1),1.1)
        regions.append((x,y,X,Y,op,cl,xx,yy,feather,sm(ot),sm(ct),sm(bt)))
    atlas=Image.new("RGBA",(width*12,height))
    for i in range(12):
        q=(i/6 if i<=6 else (i-6)/5);img=origin.copy()
        for side,(x,y,X,Y,op,cl,xx,yy,mask,top,last,base) in enumerate(regions):
            if i==0 or i>6 and side>0:continue
            up=top*(1-q)+last*q;low=base*(1-q)+last*q
            upper=np.clip(up+1-yy,0,1);lower=np.clip(yy-low+.5,0,1)*(1-upper)
            y1=yy+(last-up)*np.clip(yy/np.maximum(up,1),0,1)
            y2=yy+(last+3-low)*np.clip((yy.shape[0]-yy)/np.maximum(yy.shape[0]-low,1),0,1)
            skin1=cv2.remap(cl,xx,y1.astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
            skin2=cv2.remap(cl,xx,y2.astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
            moved=skin1*upper[:,:,None]+skin2*lower[:,:,None]+op*(1-upper-lower)[:,:,None]
            if q>=.999:moved=cl
            amount=mask*min(1,5*q);img[y:Y,x:X]=np.uint8(np.clip(op*(1-amount)+moved*amount,0,255))
        atlas.paste(Image.fromarray(img),(i*width,0))
    return atlas
