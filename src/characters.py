"""Data-only character packs, per-role storage and explicit public Release updates."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import zipfile

HERE = Path(__file__).resolve().parent
REPO = "cbhhhhhhh/cartethyia-codex-pet"
# Frozen historical indexes remain available to earlier installed clients.
CATALOG = "index-042.json"
INDEX = f"https://raw.githubusercontent.com/{REPO}/main/characters/{CATALOG}"
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
VERSION = re.compile(r"(?:0|[1-9]\d{0,5})(?:\.(?:0|[1-9]\d{0,5})){2}")
MAX_BYTES = 1792 * 1024 * 1024
META = "character.json"
SUMS = "checksums.json"


def support():
    default = Path(os.environ["LOCALAPPDATA"]) / "CartethyiaPet" if os.name == "nt" else Path.home() / "Library/Application Support/CodexPetPlus"
    return Path(os.getenv("PET_PLUS_HOME", default))


def bundled():
    path = HERE / "pets"
    return path if path.is_dir() else HERE.parent / "art/pets"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf8") as tmp:
        json.dump(value, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
    os.replace(tmp.name, path)


def version(value):
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise ValueError("角色版本应为 X.Y.Z")
    return tuple(map(int, value.split(".")))


def role_id(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("无效的角色 ID")
    if os.name == "nt" and os.path.isreserved(value):
        raise ValueError("无效的 Windows 角色 ID")
    return value


def local_role(value):
    if not isinstance(value,str) or not re.fullmatch(r"[\w-][\w -]{0,63}",value):
        raise ValueError("无效的本地角色目录")
    if os.name == "nt" and os.path.isreserved(value):
        raise ValueError("无效的 Windows 角色目录")
    return value


def base_path(role):
    return support() / "characters" / role_id(role)


unavailable = set()


def latest_root(role):
    local_role(role)
    shipped = bundled() / role
    slot = support() / "characters" / role
    try:
        active = read(slot / "current.json")["version"]
        newer = version(active)
        candidate = slot / "versions" / active
        if role not in unavailable and (candidate / META).is_file():
            bundled_version = version(read(shipped / META)["version"]) if (shipped / META).is_file() else ()
            if newer > bundled_version or (newer == bundled_version and not split_player()):
                return candidate
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if (shipped / "pet.json").is_file():
        return shipped
    return Path(os.getenv("CODEX_HOME", Path.home()/".codex")) / "pets" / role


def split_player():
    return (HERE/"index-043.json").is_file() or (os.name == "nt" and (HERE.parent/"windows-build.json").is_file() and (HERE.parent/"windows/windows-rsa.pub").is_file())


def classic_root(role, latest):
    # Downloadable packs carry the exact classic edition for offline switching.
    # Keep the separate layout readable for upgrades and developer builds.
    nested = latest / "classic"
    if (nested / META).is_file():
        return nested
    return bundled().parent / "legacy-pets" / role


def root(role, *, honor_classic=True):
    current = latest_root(role)
    if honor_classic and not split_player() and (support()/"characters"/role/"use-classic").is_file():
        classic = classic_root(role, current)
        if (classic / META).is_file():
            return classic
    return current


def select_edition(role, classic):
    slot = base_path(role)
    current = latest_root(role)
    legacy = classic_root(role, current)
    if not (legacy/META).is_file() or not (current/META).is_file():
        raise ValueError("此角色包未提供经典版")
    marker = slot/"use-classic"
    if classic:
        slot.mkdir(parents=True, exist_ok=True, mode=0o700)
        marker.touch()
    else:
        marker.unlink(missing_ok=True)
    return metadata(root(role))


def metadata(path):
    data = read(path / META)
    if data.get("schemaVersion") != 1:
        raise ValueError("不支持的角色包格式")
    role_id(data.get("id"))
    version(data.get("version"))
    for key in ("name", "nameEN", "shortName", "persona", "description"):
        if not isinstance(data.get(key), str) or not 0 < len(data[key]) <= 4096:
            raise ValueError("角色字段无效 " + key)
    return data


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def safe_name(value):
    p = PurePosixPath(value)
    if (not value or not value.isascii() or not re.fullmatch(r"[A-Za-z0-9_./-]+", value)
            or p.is_absolute() or str(p) != value or any(v.startswith(".") for v in p.parts)
            or any(v.endswith(".") or re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", v) for v in p.parts)
            or p.suffix not in (".json", ".webp", ".png", ".mov", ".mp4", ".mask")
            or (p.suffix in (".mov", ".mp4", ".mask") and not re.fullmatch(r"films/[a-z0-9_-]{1,48}\.(?:mov|mp4|mask)",value))):
        raise ValueError("角色包文件路径无效")
    return value


def image_size(file):
    with file.open("rb") as f:
        data = f.read(32)
    if file.suffix == ".png" and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        return int.from_bytes(data[16:20],"big"),int.from_bytes(data[20:24],"big")
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        codec = data[12:16]
        if codec == b"VP8X":
            return 1+int.from_bytes(data[24:27],"little"),1+int.from_bytes(data[27:30],"little")
        if codec == b"VP8L" and data[20:21]==b"\x2f":
            bits=int.from_bytes(data[21:25],"little")
            return 1+(bits & 0x3fff),1+((bits >> 14) & 0x3fff)
        if codec == b"VP8 " and data[23:26]==b"\x9d\x01\x2a":
            return int.from_bytes(data[26:28],"little") & 0x3fff,int.from_bytes(data[28:30],"little") & 0x3fff
    raise ValueError("图片格式无效 " + file.name)


def validate_motion(path, meta, clips):
    directory = path / "motion"
    if not directory.exists() and "motionFormat" not in meta:
        return
    manifest = directory / "rig.json"
    if directory.is_symlink() or manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size > 1_048_576:
        raise ValueError("角色动作描述无效")
    data = read(manifest)
    if (meta.get("motionFormat", 1) != 1 or data.get("version") != 1 or data.get("role") != meta["id"]
            or data.get("canvas") != [288,312] or data.get("headCells") != 12):
        raise ValueError("角色动作格式不匹配")
    for key in ("neck","hip","span","upper","lower","leg","accent"):
        value = data.get(key)
        if type(value) not in (int,float) or not 0.1 <= value <= 312:
            raise ValueError("角色关节位置无效")
    sizes = {}
    arm_grid = data.get("armCels")
    if "armCels" in data and (arm_grid != {"limit":147,"step":1.5,"columns":16,"count":197}
                                or data.get("integratedArms") is not True):
        raise ValueError("整臂姿势图集格式无效")
    for name in (("body","eyes","props","arm0","arm1") if arm_grid else ("body","eyes","props")):
        file = directory / (name+".webp")
        if file.is_symlink() or not file.is_file() or file.stat().st_size > 16*1024*1024:
            raise ValueError("缺少动作绘制素材 " + name)
        w,h = sizes[name] = image_size(file)
        if min(w,h) < 1 or w*h > 8_388_608 or (name == "eyes" and w % 12):
            raise ValueError("动作绘制素材尺寸无效")
    parts = data["parts"]
    expected = {"body","head","hair"} | {k+str(i) for k in ("upper","sleeve","hand","thigh","shin") for i in (0,1)}
    if "integratedArms" in data:
        if type(data["integratedArms"]) is not bool:
            raise ValueError("角色手臂格式无效")
        if data["integratedArms"]:
            expected.difference_update(("sleeve0","sleeve1","hand0","hand1"))
            expected.update(("forearm0","forearm1"))
    if arm_grid:
        expected.difference_update(("upper0","upper1","forearm0","forearm1"))
        expected.update(("arm0","arm1","yoke0","yoke1"))
    if "legs" in data:
        expected.update(("foot0","foot1"))
        legs = data["legs"]
        if not isinstance(legs,list) or len(legs)!=2:
            raise ValueError("角色需要左右两条腿")
        for chain in legs:
            if not isinstance(chain,dict) or not all(type(chain.get(k)) in (int,float) and 1<=chain[k]<=100 for k in ("thigh","shin")):
                raise ValueError("角色腿长无效")
            sole = chain.get("sole")
            if (not isinstance(sole,list) or not 3<=len(sole)<=64 or
                    not all(isinstance(p,list) and len(p)==2 and all(type(v) in (int,float) and -64<=v<=64 for v in p) for p in sole)):
                raise ValueError("角色脚掌支撑轮廓无效")
    if set(parts) != expected or len(data["objects"]) > 256:
        raise ValueError("角色关节图层不完整")
    def region(rect, size):
        if (not isinstance(rect,list) or len(rect)!=4 or any(type(v) is not int for v in rect)
                or min(rect[:2])<0 or min(rect[2:])<1 or rect[0]+rect[2]>size[0] or rect[1]+rect[3]>size[1]):
            raise ValueError("角色纹理区域无效")
    for name,desc in parts.items():
        if arm_grid and name in ("arm0","arm1"):
            cols,count=arm_grid["columns"],arm_grid["count"]
            rows=(count+cols-1)//cols
            w,h=sizes[name]
            if w%cols or h%rows or desc["rect"] != [0,0,w//cols,h//rows]:
                raise ValueError("整臂姿势格尺寸无效")
        else:
            region(desc["rect"], sizes["body"])
        if (len(desc["pivot"])!=2 or not all(0<=p<=1 for p in desc["pivot"]) or
                len(desc["size"])!=2 or not all(.1<=v<=400 for v in desc["size"]) or not -180<=desc["artAngle"]<=180):
            raise ValueError("角色关节锚点无效")
    for name,rect in data["objects"].items():
        role_id(name)
        if name in parts: raise ValueError("道具与图层重名")
        region(rect,sizes["props"])
    actions=data["actions"]
    if len(actions)>420 or set(clips)!={k for k in actions if not k.startswith("@")} or "@idle" not in actions:
        raise ValueError("动作目录与关节表不一致")
    for item in actions.values():
        if (not re.fullmatch("[A-Za-z]{1,24}",item["gesture"]) or not isinstance(item.get("style"),str)
                or len(item["style"])>24 or not .5<=item["seconds"]<=30 or type(item["ordinal"]) is not int
                or not isinstance(item["props"],list) or len(item["props"])>3 or set(item["props"])-data["objects"].keys()):
            raise ValueError("动作节拍或道具无效")



def validate(path):
    m = metadata(path)
    pet = read(path/"pet.json")
    if pet["id"] != m["id"] or pet["spritesheetPath"] != "spritesheet.webp":
        raise ValueError("基础图集与角色不符")
    required = {"spritesheet.webp", safe_name(m["cover"])}
    book = read(path/"pet-plus.json")
    clips = book["clips"]
    movie = m.get("motionFormat") == 2
    classic = path / "classic"
    if classic.exists():
        if not movie or classic.is_symlink() or (classic / "classic").exists():
            raise ValueError("经典版只能随视频角色包提供一层")
        previous = validate(classic)
        if (previous["id"] != m["id"] or previous.get("motionFormat") == 2
                or version(previous["version"]) >= version(m["version"])):
            raise ValueError("经典版与当前角色或版本不匹配")
    if movie:
        import film_pack
        variant = m.get("distribution")
        if variant and (classic.exists() or variant != ("windows-standard" if os.name=="nt" else "mac-standard")):
            raise ValueError("角色包不适用于此平台")
        required.update(film_pack.validate(path, book, variant))
    elif any(p.suffix in (".mp4", ".mov", ".mask") for p in path.rglob("*")):
        raise ValueError("图集角色包含视频")
    entries = read(path/"repertoire.json")
    pictures = read(path/"gallery.json")
    if not clips or set(clips) != {x["title"] for x in entries} or len(entries) != len(clips):
        raise ValueError("动作目录与动画不一致")
    if movie:
        for entry in entries:
            clip = clips[entry["title"]]
            film = clip["film"]
            if (entry.get("id") != film["id"] or entry.get("master") != film["master"]
                    or entry.get("poster") != clip["poster"] or entry.get("group") != clip["group"]
                    or entry.get("system") != clip.get("system", False)):
                raise ValueError("预览与实际动作不一致")
        if set(m.get("actionAliases",{}).values()) - clips.keys():
            raise ValueError("动作别名指向缺失的影片")
    for clip in (() if movie else clips.values()):
        name = safe_name(clip["file"])
        n = clip["frames"]
        if not name.startswith("clips/") or not 1 <= n <= 48 or not 1 <= clip.get("fps",8) <= 30:
            raise ValueError("动作规格无效")
        line = clip.get("timeline", list(range(n)))
        if not line or len(line) > 1800 or any(type(i) != int or not 0 <= i < n for i in line):
            raise ValueError("动作时间轴无效")
        anchors = clip.get("drawnCels", [])
        if anchors and (not isinstance(anchors,list) or any(type(i) != int or not 0 <= i < n for i in anchors)
                        or anchors != sorted(set(anchors)) or anchors[0] != 0 or anchors[-1] != n-1):
            raise ValueError("收势画帧索引无效")
        required.add(name)
    ids = {role_id(p["id"]) for p in pictures}
    if len(ids) != len(pictures):
        raise ValueError("配图标识重复")
    required.update("portraits/" + i + ".png" for i in ids)
    behavior = read(path/"behavior.json")
    refs = [item for key in ("idle","turn","moves","whisper","click","drag","impacts")
            for item in behavior.get(key, [])]
    refs += [title for group in behavior.get("categories",[]) for title in group["actions"]]
    refs += [title for phase in behavior.get("work",{}).values() for title in phase["clips"]]
    refs += list(behavior.get("cues",{}))
    if set(refs) - clips.keys() or any(set(c.get("pictures",[]))-ids for c in behavior.get("cues",{}).values()):
        raise ValueError("行为引用了缺失的动作或配图")
    for name in required:
        file = path/name
        if not file.is_file() or file.is_symlink():
            raise ValueError("缺少素材 " + name)
        width,height=image_size(file)
        if width*height>8_388_608 or min(width,height)<1:
            raise ValueError("图片尺寸超限 "+name)
        if name=="spritesheet.webp" and (width!=1536 or height not in (1872,2288)):
            raise ValueError("基础图集尺寸无效")
    for clip in (() if movie else clips.values()):
        width,height=image_size(path/clip["file"])
        if width%clip["frames"] or width//clip["frames"]>512 or height>512:
            raise ValueError("动画图集与帧数不匹配")
    for key in ("idle","sleep","waking","bedtime"):
        if set(read(path/"pet-plus.json").get(key,[]))-clips.keys():
            raise ValueError("缺少休息动作")
    if any(v not in clips for v in m.get("actionAliases",{}).values()):
        raise ValueError("动作别名错误")
    if not movie:
        validate_motion(path,m,clips)
    return m


def export(path, output):
    m = validate(path)
    files = sorted(p for p in path.rglob("*") if p.is_file() and not p.name.startswith(".") and p.name != SUMS)
    sums = {safe_name(p.relative_to(path).as_posix()): digest(p) for p in files}
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output,"w") as z:
        for name in [*sums, SUMS]:
            data = (json.dumps(sums, sort_keys=True).encode() if name == SUMS else (path/name).read_bytes())
            info = zipfile.ZipInfo(name, (2024,1,1,0,0,0))
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=3)
    return dict(id=m["id"], version=m["version"], sha256=digest(output))


def install(archive, expected=None):
    if archive.stat().st_size > MAX_BYTES:
        raise ValueError("角色包过大")
    home = support()/"characters"
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=home) as temp:
        work = Path(temp)
        with zipfile.ZipFile(archive) as z:
            files = z.infolist()
            if len(files)>2048 or sum(i.file_size for i in files)>MAX_BYTES:
                raise ValueError("角色包容量超限")
            names = set()
            for i in files:
                name = safe_name(i.filename)
                if name.casefold() in names or stat.S_ISLNK(i.external_attr >> 16) or i.file_size > (192 if name.endswith(".mov") else 64 if name.endswith(".mp4") else 32)*1024*1024:
                    raise ValueError("包内出现重复文件或无效文件")
                names.add(name.casefold())
                p = work/name
                p.parent.mkdir(parents=True, exist_ok=True)
                with z.open(i) as src, p.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
        sums = read(work/SUMS)
        actual = {p.relative_to(work).as_posix(): digest(p) for p in work.rglob("*") if p.is_file() and p.name != SUMS}
        if actual != sums:
            raise ValueError("角色包校验失败")
        m = validate(work)
        if expected and (expected["id"], expected["version"]) != (m["id"], m["version"]):
            raise ValueError("角色包与更新目录不符")
        slot = base_path(m["id"])
        (slot/"versions").mkdir(parents=True, exist_ok=True)
        with (slot/"write.lock").open("a") as lock:
            if os.name == "posix":
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX)
            elif os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            # A display preference must not lower the installed version floor.
            previous = root(m["id"], honor_classic=False)
            if (previous/META).is_file():
                installed = metadata(previous)["version"]
                if version(installed)>version(m["version"]):
                    raise ValueError("已安装较新版本")
                if installed == m["version"]:
                    before = {name:digest(previous/name) for name in actual if (previous/name).is_file()}
                    if before != actual or set(actual) != {p.relative_to(previous).as_posix() for p in previous.rglob("*") if p.is_file() and p.name != SUMS and not p.name.startswith(".")}:
                        raise ValueError("同版本素材不一致，请提高角色包版本")
                    (slot/"use-classic").unlink(missing_ok=True)
                    return m
            dest = slot/"versions"/m["version"]
            if not dest.exists():
                os.rename(work,dest)
            elif read(dest/SUMS) != sums:
                raise ValueError("本机存在内容不同的同版本角色包")
            put(slot/"current.json", {"version":m["version"]})
            (slot/"use-classic").unlink(missing_ok=True)
        return m


def profile_folder(profile, role, legacy_role="cartethyia"):
    parent = profile/"characters"
    parent.mkdir(exist_ok=True, parents=True)
    target = parent/local_role(role)
    if target.exists():
        return target
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        staging = Path(tmp)/"content"
        staging.mkdir()
        if role == legacy_role:
            for name in ("history.json","memory.json","interaction.json","images","stickers"):
                source = profile/name
                if source.is_file():
                    try:
                        data = read(source)
                    except (ValueError,OSError):
                        # Keep the original on disk. A damaged archive must not prevent fetching tasks.
                        continue
                    if isinstance(data, list):
                        for pair in data:
                            if isinstance(pair,dict) and isinstance(pair.get("art"),list):
                                rewritten=[]
                                for old in pair["art"]:
                                    f=Path(old)
                                    if f.parent.name=="portraits" and (root(role)/"portraits"/f.name).is_file():
                                        f=root(role)/"portraits"/f.name
                                    elif f.parent==profile/"stickers":
                                        f=target/"stickers"/f.name
                                    rewritten.append(str(f))
                                pair["art"]=rewritten
                            if isinstance(pair,dict) and pair.get("image") and Path(pair["image"]).parent == profile/"images":
                                pair["image"] = str(target/"images"/Path(pair["image"]).name)
                    put(staging/name,data)
                elif source.is_dir() and not source.is_symlink():
                    shutil.copytree(source, staging/name, ignore=shutil.ignore_patterns(".*"))
        try:
            staging.rename(target)
        except FileExistsError:
            pass
    return target


def remote_index():
    with urlopen(Request(INDEX,headers={"User-Agent":"CodexPetPlus/0.4.2"}),timeout=20) as response:
        data = json.loads(response.read(256*1024))
    return data["characters"]


def update(role, apply, notify=None):
    role_id(role)
    marker = base_path(role)/"use-classic"
    if marker.is_file() and (classic_root(role, latest_root(role))/META).is_file():
        raise ValueError("当前为经典版，请先在角色库切回新版，再检查更新")
    entry = next((m for m in remote_index() if m["id"] == role),None)
    if not entry:
        raise ValueError("公开目录中没有这个角色")
    v = entry["version"]
    version(v)
    expected = f"https://github.com/{REPO}/releases/download/pack-{role}-v{v}/{role}-{v}.petpack"
    if entry.get("url")!=expected or not re.fullmatch("[0-9a-f]{64}",entry["sha256"]):
        raise ValueError("更新来源无效")
    installed = root(role)
    current = metadata(installed)["version"] if (installed/META).is_file() else ""
    if not apply or (current and version(current)>=version(v)):
        return dict(current=current,available=v,updated=False)
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)/"update.petpack"
        with urlopen(Request(expected,headers={"User-Agent":"CodexPetPlus/0.4.2"}),timeout=60) as src,p.open("wb") as dst:
            progress = os.getenv("PET_PLUS_PROGRESS") == "1"
            size = getattr(src, "headers", {}).get("Content-Length", "")
            total = int(size) if size.isdecimal() else 0
            tick = 0
            while chunk := src.read(1024*1024):
                if dst.tell()+len(chunk)>MAX_BYTES:
                    raise ValueError("下载超过角色包大小限制")
                dst.write(chunk)
                if notify: notify(dst.tell(),total)
                if progress and dst.tell() >= tick:
                    size = f" / {total/1048576:.0f}" if total else ""
                    print(f"PROGRESS 已下载 {dst.tell()/1048576:.0f}{size} MiB", flush=True)
                    tick = dst.tell() + 2*1024*1024
        if notify: notify(0,0)
        if progress:
            print("PROGRESS 正在核对校验值和角色文件…", flush=True)
        if digest(p)!=entry["sha256"]:
            raise ValueError("下载的角色包校验失败")
        install(p,entry)
    return dict(current=v,available=v,updated=True)


if __name__=="__main__":
    if os.name=="nt":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser=argparse.ArgumentParser()
    parser.add_argument("operation",choices=["import","check","update","export","classic","latest"])
    parser.add_argument("value")
    parser.add_argument("output",nargs="?")
    args=parser.parse_args()
    try:
        if os.name=="nt" and split_player() and args.operation!="export":
            import win_store
            if args.operation!="import":
                raise ValueError("请在角色库中管理现行 Windows 资源")
            with win_store.locked():
                result=metadata(root(win_store.import_file(Path(args.value))))
        elif args.operation=="import":
            result=install(Path(args.value))
        elif args.operation in ("classic","latest"):
            result=select_edition(args.value,args.operation=="classic")
        elif args.operation=="export":
            result=export(Path(args.value), Path(args.output))
        else:
            result=update(args.value,args.operation=="update")
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, zipfile.BadZipFile) as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
