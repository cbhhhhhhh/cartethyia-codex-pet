"""Compare Windows native-widget captures with the same released Mac frame and panel geometry."""
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont

repo=Path(__file__).resolve().parents[1]
mac=repo/"docs/qa/0.2.2"
directory=Path(sys.argv[1]);out=Path(sys.argv[2])
out.mkdir(parents=True,exist_ok=True)
modes=("composer","plain-reply","illustrated-reply","action-cue","work-details")
native=json.loads((directory/"parity.json").read_bytes())["screens"]
summary={}
for mode in modes:
    a=Image.open(mac/(mode+".png")).convert("RGB")
    b=Image.open(directory/(mode+".png")).convert("RGB")
    assert a.size==b.size,(mode,a.size,b.size)
    width,height=native[mode]["pet"]
    def sprite(im):
        x,y=im.width//2-width,im.height-16-2*height
        return np.array(im.crop((x,y,x+2*width,y+2*height)),dtype=np.int32)
    left,right=sprite(a),sprite(b)
    mask1=np.max(abs(left-[241,243,234]),axis=2)>24
    mask2=np.max(abs(right-[241,243,234]),axis=2)>24
    overlap=float((mask1&mask2).sum()/(mask1|mask2).sum())
    mae=float(abs(left-right).mean())
    assert overlap>.86 and mae<10,(mode,overlap,mae)
    summary[mode]=dict(native[mode],capture_px=list(a.size),silhouette_iou=round(overlap,3),sprite_mean_abs_rgb=round(mae,2))
    w,h=a.size
    pair=Image.new("RGB",(w*2,h+40),"#f1f3ea")
    draw=ImageDraw.Draw(pair)
    font=ImageFont.truetype("segoeui.ttf",22)
    draw.text((18,5),"macOS 0.2.2",font=font,fill="#38544f")
    draw.text((w+18,5),"Windows 0.2.2",font=font,fill="#38544f")
    pair.paste(a,(0,40));pair.paste(b,(w,40))
    pair.save(out/(mode+".webp"),lossless=True,method=6)
(out/"cards.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf8")
print(json.dumps(summary,ensure_ascii=False))
