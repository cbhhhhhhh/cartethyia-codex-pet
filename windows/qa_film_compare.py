"""Match recording landmarks by action entry, preserving the entire Mac and Windows windows."""
import argparse,io,json,os,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
p=argparse.ArgumentParser();p.add_argument("captures",type=Path);p.add_argument("output",type=Path)
a=p.parse_args();repo=Path(__file__).resolve().parents[1];a.output.mkdir(parents=True,exist_ok=True)
f=ImageFont.truetype(str(Path(os.environ["WINDIR"])/"Fonts/msyh.ttc"),16);small=ImageFont.truetype(str(Path(os.environ["WINDIR"])/"Fonts/msyh.ttc"),13)
def snap(path,t):
    data=subprocess.check_output(["ffmpeg","-loglevel","error","-ss",f"{t:.4f}","-i",str(path),"-frames:v","1","-f","image2pipe","-vcodec","png","pipe:1"])
    return Image.open(io.BytesIO(data)).convert("RGB")
rows=[]
for r in json.loads((repo/"characters/index-042.json").read_bytes())["characters"]:
    role=r["id"];win=a.captures/role;mac=repo/"docs/qa/0.4.2"/role
    card=Image.new("RGB",(832,520),"#edf0f2");draw=ImageDraw.Draw(card)
    draw.text((14,7),r["name"]+"   ·   macOS / Windows",font=f,fill="#1d2630")
    cols=[("handoff",1,"专属表演"),("work",2,"等待审批"),("sleep",1,"睡眠"),("gaze",5,"向右注视")]
    for col,(mode,index,label) in enumerate(cols):
        m=json.loads((mac/(mode+".json")).read_bytes());w=json.loads((win/(mode+".json")).read_bytes())
        names=list(dict.fromkeys(v["action"] for v in m if "action" in v))
        key=names[min(index,len(names)-1)]
        for n,(folder,seq,system) in enumerate(((mac,m,"Mac"),(win,w["events"],"Windows"))):
            at=next(v["seconds"] for v in seq if v.get("action")==key)
            # Both samples show the same performed track, 16 frames into its entry.
            t=at+16/24
            img=snap(folder/(mode+".mp4"),t)
            img.thumbnail((194,190),Image.Resampling.LANCZOS)
            x=col*208+(208-img.width)//2;y=52+n*230+(190-img.height)//2
            card.paste(img,(x,y));draw.text((col*208+10,242+n*230),system+"  ·  "+f"{t:.2f} s",font=small,fill="#27394b")
            rows.append(dict(role=role,case=mode,action=key,system=system,seconds=round(t,3)))
        draw.text((col*208+10,31),label,font=small,fill="#27394b")
    card.save(a.output/(role+".webp"),quality=90)
(a.output/"landmarks.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
