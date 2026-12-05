"""Verified, separately installed Windows 2K tracks. Movie masters stay inside the role pack."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import tempfile
from urllib.request import Request, urlopen
import zipfile
import characters

INDEX = Path(__file__).resolve().parents[1] / "characters/windows-film-042.json"


def entries():
    return {e["id"]: e for e in characters.read(INDEX)["characters"]}


def mp4_info(source):
    """Inspect ISOBMFF sample tables without launching a player or reading the media payload."""
    def boxes(read, start, end):
        position = start
        while position + 8 <= end:
            read.seek(position)
            size, kind = struct.unpack(">I4s", read.read(8))
            header = 8
            if size == 1:
                size, = struct.unpack(">Q", read.read(8))
                header = 16
            elif size == 0:
                size = end-position
            if size < header or position+size > end:
                raise ValueError("影片容器损坏")
            yield kind, position+header, position+size
            position += size
    import io
    with Path(source).open("rb") as f:
        size = f.seek(0, 2)
        for kind, a, b in boxes(f, 0, size):
            if kind == b"moov" and b-a <= 8*1024**2:
                f.seek(a)
                table = io.BytesIO(f.read(b-a))
                break
        else:
            raise ValueError("影片目录不存在")
    def children(bounds):
        return {k: (a,b) for k,a,b in boxes(table,*bounds)}
    root = children((0, len(table.getbuffer())))
    trak = children(root[b"trak"])
    media = children(trak[b"mdia"])
    stbl = children(children(media[b"minf"])[b"stbl"])
    def value(box, offset, fmt):
        table.seek(box[0]+offset)
        return struct.unpack(fmt, table.read(struct.calcsize(fmt)))
    n, = value(stbl[b"stsz"], 8, ">I")
    w,h = value(stbl[b"stsd"], 8+8+24, ">HH")
    version, = value(media[b"mdhd"],0,">B")
    scale, = value(media[b"mdhd"], 20 if version==1 else 12, ">I")
    count, = value(stbl[b"stts"],4,">I")
    if count>65536: raise ValueError("影片时间表过长")
    durations=[value(stbl[b"stts"],8+8*i,">II") for i in range(count)]
    if sum(s for s,t in durations)!=n or any(t*24!=scale for s,t in durations):
        raise ValueError("影片不是 24 fps")
    return w,h,n


def hd_root(role, version):
    characters.role_id(role)
    characters.version(version)
    return characters.support()/"film-2k"/role/version


def hd_folder(base):
    meta = characters.read(base/characters.META)
    dest = hd_root(meta["id"],meta["version"])
    return dest if (dest/"manifest.json").is_file() else None


def install_hd(archive, base, progress=lambda done,total:None):
    meta=characters.metadata(base)
    role,ver=meta["id"],meta["version"]
    spec=entries().get(role,{})
    if spec.get("version")!=ver or archive.stat().st_size!=spec.get("bytes") or characters.digest(archive)!=spec["sha256"]:
        raise ValueError("高清资源版本、大小或 SHA-256 不符")
    clips={v["film"]["id"]:v for v in characters.read(base/"pet-plus.json")["clips"].values() if "film" in v}
    sums=characters.read(base/characters.SUMS)
    dest=hd_root(role,ver)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage=Path(tmp)/"pack"
        stage.mkdir()
        names=z.namelist()
        allowed={"manifest.json",*("films/"+k+".mp4" for k in clips)}
        if set(names)!=allowed or len(names)!=len(allowed) or len(clips)!=51 or z.getinfo("manifest.json").file_size>262144:
            raise ValueError("高清文件目录不符")
        raw=z.read("manifest.json")
        manifest=json.loads(raw)
        if manifest.get("id")!=role or manifest.get("version")!=ver or tuple(manifest.get(k) for k in ("schemaVersion","width","height","fps","matrix","range","layout"))!=(1,2048,4096,24,"bt709","limited","premultiplied-rgb-over-grayscale-alpha") or set(manifest["clips"])!=set(clips):
            raise ValueError("高清清单与角色不符")
        (stage/"films").mkdir()
        for i,(key,clip) in enumerate(clips.items()):
            entry=manifest["clips"][key]
            name="films/"+key+".mp4"
            if not re.fullmatch(r"[a-z0-9_-]{1,48}",key) or entry["file"]!=name or entry["masterSHA256"]!=sums[clip["film"]["master"]] or entry["frames"]!=clip["frames"] or z.getinfo(name).file_size>128*1024**2:
                raise ValueError("高清轨道与母片不符 "+key)
            out=stage/name
            with z.open(name) as inp,out.open("xb") as target:
                shutil.copyfileobj(inp,target,1024**2)
            if characters.digest(out)!=entry["sha256"] or mp4_info(out)!=(2048,4096,clip["frames"]):
                raise ValueError("高清轨道校验失败 "+key)
            progress(i+1,len(clips))
        (stage/"manifest.json").write_bytes(raw)
        if dest.exists():
            existing = characters.read(dest/"manifest.json")
            if existing!=manifest or any(not (dest/v["file"]).is_file() or characters.digest(dest/v["file"])!=v["sha256"] for v in manifest["clips"].values()):
                raise ValueError("本机同版本高清缓存不同，请移走损坏的缓存后重试")
        else:
            stage.rename(dest)
    return dest


def download_hd(base,progress):
    meta=characters.metadata(base)
    entry=entries()[meta["id"]]
    if entry["version"]!=meta["version"]: raise ValueError("请先更新角色")
    canonical=f"https://github.com/{characters.REPO}/releases/download/pack-{meta['id']}-v{meta['version']}/{meta['id']}-{meta['version']}-portable-2k.zip"
    if entry["url"]!=canonical: raise ValueError("高清来源无效")
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"portable.zip"
        with urlopen(Request(canonical,headers={"User-Agent":"CodexPetPlus/0.4.2"}),timeout=60) as response,file.open("xb") as out:
            while chunk:=response.read(1024**2):
                if out.tell()+len(chunk)>entry["bytes"]: raise ValueError("高清文件超出清单大小")
                out.write(chunk)
                progress(out.tell(),entry["bytes"])
        return install_hd(file,base,progress)
