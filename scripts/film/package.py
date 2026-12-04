"""Assemble the Cartethyia movie edition from reviewed transparent masters and proxies."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"src"))
import characters

SHOW={
    "violin":("小提琴 拉琴 演奏一曲","这一小段，拉给你听。","听见最后那个轻轻落下的音了吗？","calm"),
    "write":("写字 写手记 记一笔","今天这一页，想把你的努力也写进去。","等我一下，最后一笔。","focused"),
    "spin":("转圈 转一圈 转个圈","看，裙摆也跟着转了一圈。","唔，差点转过头了。","happy"),
    "bow":("行礼 行个礼 鞠躬","请收下小骑士的敬意。","很高兴与你同行。","calm"),
    "tea":("喝茶 热茶","茶还很烫，慢慢来。","陪我歇一小会儿吧。","calm"),
    "flower":("送花 一朵花 开花","这一朵，送给你。","摊开手，让我给你看样东西。","happy"),
    "heart":("比心 送心","嘘，悄悄给你一颗心。","接住了吗？","happy"),
    "read":("读书 看书 翻书","这段我很喜欢，要一起读吗？","陪我再看一页吧。","focused"),
    "butterfly":("蝴蝶","轻一点，它好像愿意停一会儿。","看，是一位小小的访客。","curious"),
    "dance":("跳舞 跳支舞 跳一支舞 圆舞曲","愿意陪我跳这一支吗？","跟着我的拍子，慢慢来。","happy"),
    "hug":("抱抱 拥抱 抱一下 小熊","让小熊替我抱抱你，好吗？","今天辛苦了。来，把烦恼也交给小熊吧。","calm"),
    "car":("小车 赛车","等一等，我也要跟上！","猜猜谁先到终点？","curious"),
}
WORK={"thinking":"think","working":"work","review":"review","waiting-for-approval":"wait","success":"success","error":"error"}
STATES={"idle":"idle","running-left":"runleft","running-right":"run","waving":"tap","jumping":"success",
        "failed":"error","waiting":"wait","running":"work","review":"review","held":"held",
        "land":"land","bump":"bump","talk":"talk","listen":"listen","sleep":"nap","walk":"walk"}
GROUPS={"日常":"idle scarf look stretch","工作":"think work review wait success error","移动":"turn walk run walkleft runleft carleft",
        "互动":"tap held land bump","交谈":"listen talk","休息":"nap"}
GROUP={k:g for g,items in GROUPS.items() for k in items.split()}


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


def poster(src, frame, output, size=192):
    filters=(f"select=eq(n\\,{frame}),split=2[c][a];"
             "[c]crop=640:640:0:0,format=gbrp[p];"
             "[a]crop=640:640:0:640,format=gray[m];"
             f"[p][m]alphamerge,format=gbrap,unpremultiply=inplace=1,scale={size}:{size}:flags=area,format=rgba")
    sp.run(["ffmpeg","-v","error","-y","-i",src,"-filter_complex",filters,"-frames:v","1",output],check=True)


def assemble(media, path, *, original=None, cuts=None, shows=None, version="2.0.0",
             include_classic=False, aliases=None):
    original = original or ROOT/"art/pets/cartethyia"
    shows = SHOW if shows is None else shows
    if include_classic:
        shutil.copytree(original,path/"classic",ignore=shutil.ignore_patterns(".*"))
    for name in ["pet.json","gallery.json","spritesheet.webp"]:
        shutil.copyfile(original/name,path/name)
    for name in ["portraits","display"]:
        shutil.copytree(original/name,path/name,ignore=shutil.ignore_patterns(".*"))
    for name in ["films","posters"]:
        (path/name).mkdir()
    cuts=cuts or read(ROOT/"characters/film/cartethyia.json")
    titles={c["id"]:c["title"] for c in cuts}
    def names(ids):
        return [titles[k] for k in ids.split() if k in titles]
    meta=read(original/"character.json")
    meta.update(version=version,motionFormat=2,actionAliases={
        term:titles[k] for k,(terms,*_) in shows.items() if k in titles for term in terms.split()
    })
    if aliases:
        meta["actionAliases"].update({word:titles[key] for word,key in aliases.items() if key in titles})
    write(path/"character.json",meta)
    entries=[]
    clips={}
    for item in cuts:
        cut=item.copy()
        key=cut["id"]
        title=cut.pop("title")
        file=f"films/{key}.mp4"
        cut["master"]=f"films/{key}.mov"
        cut["native"]=f"films/{key}-small.mov"
        cut["mask"]=f"films/{key}.mask"
        for ext in (".mp4",".mov","-small.mov",".mask"):
            shutil.copyfile(media/(key+ext),path/"films"/(key+ext))
        n=int(sp.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries",
                               "stream=nb_frames","-of","csv=p=0",path/file]))
        image=f"posters/{key}.png"
        # The idle poster doubles as the transparent startup frame while
        # AVFoundation prepares its first layer. Keep the exact neutral pose.
        frame=cut.pop("poster",n//2)
        entry=include_classic and key=="idle"
        poster(path/file,0 if entry else frame,path/image,512 if entry else 192)
        group=GROUP.get(key,{"tidy":"日常","chaseleft":"移动"}.get(key,"表演"))
        if "gazeIndex" in cut:
            group="动态注视"
        spec=dict(file=file,frames=n,fps=24,group=group,system=key not in shows,film=cut,poster=image)
        if "travelFrames" in cut:
            spec["travel"]="walk"
        clips[title]=spec
        entries.append(dict(id=key,title=title,group=group,system=spec["system"],master=cut["master"],poster=image))
    write(path/"repertoire.json",entries)
    replacements={"向你挥手":"tap","让蝴蝶落在花上":"butterfly","轻轻挥手":"tap"}
    if original.name!="cartethyia":
        replacements.pop("让蝴蝶落在花上")
    book=dict(version=5,clips=clips,states={k:titles[v] for k,v in STATES.items()},
              replacements={k:titles[v] for k,v in replacements.items() if v in titles},
              idle=names("idle"),sleep=names("nap"),bedtime=names("nap"),waking=[])
    write(path/"pet-plus.json",book)
    old=read(original/"behavior.json")
    work={k:dict(clips=[titles[v]],lines=old["work"][k]["lines"]) for k,v in WORK.items()}
    cues={titles[k]:dict(lines=[a,b],pictures=[m+"-0",m+"-1"])
          for k,(_,a,b,m) in shows.items() if k in titles}
    behavior=dict(version=old["version"],weights=dict(idle=60,turn=10,move=5),idle=names("idle scarf tidy look stretch"),
                  turn=names("turn"),moves=names("walk run walkleft runleft"),whisper=names("talk"),click=names("tap"),
                  drag=names("held"),impacts=names("bump"),work=work,cues=cues,
                  categories=[dict(group="表演",weight=1,noMirror=False,actions=list(cues))])
    write(path/"behavior.json",behavior)
    return meta


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("media",type=Path)
    a=parser.parse_args()
    out=ROOT/"dist/characters"
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        path=Path(tmp)
        info=assemble(a.media,path)
        v=info["version"]
        name=f"cartethyia-{v}.petpack"
        record=characters.export(path,out/name)
        (out/(name+".sha256")).write_text(record["sha256"]+"  "+name+"\n")
    catalog=read(ROOT/"characters/index.json")
    record.update(name=info["name"],url=f"https://github.com/{characters.REPO}/releases/download/pack-cartethyia-v{v}/{name}")
    catalog["characters"]=[record if x["id"]==record["id"] else x for x in catalog["characters"]]
    write(ROOT/"characters/index-film.json",catalog)
    print(record)


if __name__=="__main__":
    main()
