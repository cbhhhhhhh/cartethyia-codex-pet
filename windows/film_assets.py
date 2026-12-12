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

def entries():
    import win_catalog
    return {k:dict(r["components"]["portable"],version=r["version"]) for k,r in win_catalog.catalog().items()}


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
    if (dest/"manifest.json").is_file():
        try:
            doc=characters.read(dest/"manifest.json")
            if doc.get("timeline")==meta.get("timeline") and doc["version"]==meta["version"]:
                return dest
        except (OSError,ValueError,KeyError):
            pass
    return None


def validate_hd(stage, base, rec, legacy=False):
    import packparts as pp
    from packparts import require
    clips={v["film"]["id"]:v for v in characters.read(base/"pet-plus.json")["clips"].values()}
    sums=characters.metadata(base)["components"]["hd"]
    manifest=characters.read(stage/"manifest.json")
    version=rec["sourceVersion"] if legacy else rec["version"]
    spec=rec["portableSource"] if legacy else rec["components"]["portable"]
    require(pp.stamp(manifest)==spec["manifest"] and manifest["id"]==rec["id"] and manifest["version"]==version)
    require(legacy or manifest.get("timeline")==rec["timeline"])
    require(tuple(manifest.get(k) for k in ("schemaVersion","width","height","fps","matrix","range","layout"))==
            (1,2048,4096,24,"bt709","limited","premultiplied-rgb-over-grayscale-alpha"))
    require(set(manifest["clips"])==set(clips) and len(clips)==51)
    names={"manifest.json"}
    for key,clip in clips.items():
        entry=manifest["clips"][key]
        name=characters.safe_name("films/"+key+".mp4")
        names.add(name)
        require(entry["file"]==name and entry["masterSHA256"]==sums[clip["film"]["master"]] and entry["frames"]==clip["frames"])
        out=stage/name
        require(characters.digest(out)==entry["sha256"] and mp4_info(out)==(2048,4096,clip["frames"]),"高清轨道校验失败 "+key)
    require(names=={p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file()})
    return manifest
