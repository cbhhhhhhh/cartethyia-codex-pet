"""Assemble Lily's authored four-keyframe performances, gaze atlas and dialogue portraits."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("clips", ROOT/"scripts/compile-performances.py")
clips = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clips)
out = ROOT/"art/pets/lily"
catalog = json.loads((ROOT/"art/lily-authoring.json").read_text())
titles = [a["title"] for a in catalog]

def put(name,value):
    (out/name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n")

def rows(source):
    sheet = clips.clear_exterior(np.array(Image.open(source).convert("RGBA")))
    ys = clips.dividers(sheet[:,:,3],0)
    for a,b in zip(ys,ys[1:]):
        band=sheet[a:b]
        xs=clips.dividers(band[:,:,3],1)
        yield [clips.extract(band[:,u:v]) for u,v in zip(xs,xs[1:])]

def labels(indices):
    return [titles[i] for i in indices]

# Each line answers the particular gesture. Pairs of images are suggestions, not mandatory chat art.
CUES = {
0:("要闻闻这朵吗？刚好开了。","calm"),1:("嘘，仔细听，有很轻的一声。","calm"),3:("绕了一圈，原来你在这儿。","curious"),
7:("花束后面还藏着谁呀？","happy"),8:("我看见你啦，过来一点。","happy"),9:("鼻尖沾上花粉了，帮我看看？","curious"),
10:("这一颗很小，但只送给你。","happy"),12:("轻一点，花冠要歪啦。","curious"),13:("呀！替我接住那一瓣。","sad"),
15:("花毯刚好够盖到鼻尖。","calm"),17:("唔……让我再伸个懒腰。","calm"),18:("凑近一点，只说给你听。","calm"),
19:("猜猜我偷偷换了哪支香？","curious"),27:("接住！这是给你的花瓣。","happy"),28:("把花束借你抱一会儿。","sad"),
29:("缎带打成双环，就像小兔耳朵。",""),30:("花枝也想喝一口清水。",""),31:("等翻到这一页，你就能看见它。",""),
32:("再加一滴？嗯，一滴就好。","focused"),33:("折角往里藏，一朵百合就开啦。",""),35:("这瓣有点卷，我轻轻捋一下。",""),
36:("把香囊放近一点，味道才刚刚好。",""),39:("一束给你，一束留在桌边。","happy"),41:("先别揭盖，让香气绕个圈。","curious"),
42:("左边那朵……现在戴正了吗？",""),45:("这一页，我给你的发现留了空。",""),47:("太小啦，得用镊子尖尖。","focused"),
49:("听，到最喜欢的那一小节了。",""),50:("手借我一下，跟我转半圈。",""),51:("这一声，有没有像花瓣落下？",""),
53:("先别戳，等它飘到你手边。",""),55:("把小船的愿望交给你保管。",""),56:("它比花束还软，你也摸摸。",""),
62:("还差一块……啊，在掌心里！","curious"),64:("最后补一点花蕊的颜色。","focused"),67:("看好手帕，花就要出来啦。","happy"),
69:("这块没碎，最漂亮的一块给你。",""),70:("慢慢搅，蜂蜜就会化开。",""),74:("糖纸两头扭一扭，像小花苞。",""),
83:("它还在晃呢，先忍住别笑。","happy"),85:("我轻轻放手，你看它漂多远。",""),96:("这张小卡片留给今天的你。",""),
99:("只闻一下，猜猜是哪种花。","curious"),103:("这一朵替我说，你已经很努力啦。","calm"),108:("谢谢你来看我的小小花礼。","happy")}
GROUPS = {"花艺":20,"游艺":20,"茶点":16,"四季":14,"絮语":10}
work = {
"thinking":([21],["让我把思路一滴滴理清。","稍等，我在对照手边的笔记。"]),
"working":([22],["这一段还在进行，我陪着你。","我把进展记在这张小纸上。"]),
"review":([23],["让我对着光再核对一遍。","我们把细节一项项看过。"]),
"waiting-for-approval":([24,25,26],["这一步等你点头，我把铃铛放在手边。","准备好再告诉我就好。"]),
"success":([27],["这一回合完成啦，接住这把花瓣！","记好啦，这朵小花送给你。"]),
"error":([28],["这次没走通，我陪你把记录翻开。","先缓一缓，我们再看看哪里卡住了。"])}
GALLERY=[("calm-0","轻闻百合","把一朵白百合凑近鼻尖，安静陪伴","calm"),("calm-1","托腮听你说","合起双手侧着脸倾听","calm"),
("curious-0","瓶里的秘密","举起试香瓶，盯着里面的细小光点","curious"),("curious-1","让我瞧仔细","拿起小镜片，好奇地凑近","curious"),
("happy-0","花瓣也在笑","笑着把双手和花朵举高","happy"),("happy-1","花束分你一半","抱着一小束花，眉眼弯弯","happy"),
("focused-0","只加一滴","专心调配两滴香液","focused"),("focused-1","我记下了","抬起食指，认真核对笔记","focused"),
("sad-0","抱紧小花","眼眶微湿，捧着垂下来的花","sad"),("sad-1","让我陪陪你","双手放在心口，带一点担心","sad")]

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("source",type=Path)
    ap.add_argument("--available-only",action="store_true")
    args=ap.parse_args()
    (out/"clips").mkdir(exist_ok=True,parents=True)
    index={}
    for i,a in enumerate(catalog):
        travel={4:"step",5:"float",6:"return"}.get(i)
        timing={"花艺":"生活","游艺":"玩耍","四季":"节令","茶点":"餐桌","絮语":"聊天"}.get(a["group"],a["group"])
        long_title={16:"靠着围巾小睡",23:"把完成的记录归档",49:"拉一段小提琴",50:"城堡里的圆舞曲",51:"吹响旅人的短笛"}.get(i,a["title"])
        entry=dict(file="clips/"+a["id"]+".webp",group=a["group"],frames=24,fps=12,weight=1,timeline=clips.choreography(timing,long_title))
        if travel:entry["travel"]=travel
        index[a["title"]]=entry
    for page in range(28):
        source=args.source/f"actions-{page+1:02}.png"
        subset=catalog[4*page:4*page+4]
        if all((out/index[a["title"]]["file"]).exists() for a in subset):continue
        if args.available_only and not source.exists():continue
        for poses,a in zip(rows(source),subset):
            target=out/index[a["title"]]["file"]
            if not target.exists():
                temp=target.with_suffix(".pending.webp")
                clips.clip(poses,temp)
                temp.replace(target)
    if args.available_only:return
    put("repertoire.json",[dict(id=a["id"],group=a["group"],title=a["title"]) for a in catalog])
    put("pet-plus.json",dict(version=3,clips=index,idle=titles[29:],sleep=labels([16]),waking=labels([17]),bedtime=labels([15])))
    cues={titles[i]:dict(lines=[line],**({"pictures":[mood+"-0",mood+"-1"]} if mood else {})) for i,(line,mood) in CUES.items()}
    put("behavior.json",dict(version=1,weights=dict(idle=10,turn=5,move=5),idle=labels([0,1]),turn=labels([2,3]),moves=labels([4,5,6]),
        categories=[dict(group=g,weight=w,noMirror=g=="花艺",actions=[a["title"] for a in catalog[29:] if a["group"]==g]) for g,w in GROUPS.items()],
        click=titles[7:12],drag=labels([12]),impacts=labels([13,14]),whisper=titles[18:21],
        work={k:dict(clips=labels(ii),lines=lines) for k,(ii,lines) in work.items()},cues=cues))
    pics=out/"portraits";pics.mkdir(exist_ok=True)
    for page in range(2):
        source=Image.open(args.source/f"gallery-{page+1}.png").convert("RGBA");width,height=source.size
        for k in range(5):
            col,row=k%3,k//3
            tile=source.crop((round(col*width/3),round(row*height/2),round((col+1)*width/3),round((row+1)*height/2)))
            pose=clips.extract(np.array(tile))
            pose.thumbnail((440,440),Image.Resampling.LANCZOS)
            pic=Image.new("RGBA",(448,448))
            pic.paste(pose,((448-pose.width)//2,448-pose.height))
            pic.save(pics/(GALLERY[page*5+k][0]+".png"),optimize=True)
    put("gallery.json",[dict(zip(("id","title","description","mood"),p)) for p in GALLERY])
    atlas=Image.new("RGBA",(1536,2288));display=out/"display";display.mkdir(exist_ok=True)
    def tile(index,row,frame):
        image=Image.fromarray(frame) if isinstance(frame,np.ndarray) else frame
        image.save(display/f"{row}-{index}.webp",quality=96,method=4)
        atlas.paste(image.resize((192,208),Image.Resampling.LANCZOS),(192*index,208*row))
    counts=[6,8,8,4,5,8,6,6,6]
    for page in range(3):
        for k,poses in enumerate(rows(args.source/f"base-{page+1}.png")):
            row=4*page+k
            if row>=9:break
            keys=clips.align(poses);n=counts[row]
            frames=[Image.fromarray(keys[0])]
            for a in range(3):
                frames.extend(clips.between(keys[a],keys[a+1],round((a+1)*(n-1)/3)-round(a*(n-1)/3)))
            for i,frame in enumerate(frames):tile(i,row,frame)
    gazes=[p for row in rows(args.source/"gaze.png") for p in row]
    # Native angle is clockwise from north; authored sheet is clockwise from east.
    for i in range(16):tile(i%8,9+i//8,clips.align([gazes[(i-4)%16]])[0])
    atlas.save(out/"spritesheet.webp",quality=96,method=6)
    put("pet.json",dict(id="lily",displayName="Lily",description="白百合花冠与紫粉长辫的小小调香师。",spriteVersionNumber=2,spritesheetPath="spritesheet.webp",
        displayBaseSHA256=hashlib.sha256((out/"spritesheet.webp").read_bytes()).hexdigest(),displayTiles="display"))

if __name__=="__main__":main()
