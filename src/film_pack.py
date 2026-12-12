"""Validate v2 data-only performance packs with only the standard library."""
import os
import re
import struct


def require(ok, message="视频动作描述无效"):
    if not ok:
        raise ValueError(message)


def atoms(f, start, end):
    pos = start
    for _ in range(16384):
        if pos == end:
            return
        require(pos+8 <= end)
        f.seek(pos)
        size, kind = struct.unpack(">I4s", f.read(8))
        header = 8
        if size == 1:
            require(pos+16 <= end)
            size, = struct.unpack(">Q", f.read(8))
            header = 16
        elif size == 0:
            size = end-pos
        require(header <= size <= end-pos)
        yield kind, (pos+header, pos+size)
        pos += size
    raise ValueError("视频容器条目过多")


def track(path, master, frames, compact=False):
    """Bounded ISO BMFF checks. Never execute a pack or open network tracks."""
    require(path.is_file() and not path.is_symlink(), "缺少动画视频")
    with path.open("rb") as f:
        def one(box, name):
            matches = [v for k, v in atoms(f, *box) if k == name]
            require(len(matches) == 1, "视频轨道不完整或重复")
            return matches[0]

        def part(box, length, offset=0):
            require(0 <= offset and offset+length <= box[1]-box[0])
            f.seek(box[0]+offset)
            return f.read(length)

        top = (0, os.fstat(f.fileno()).st_size)
        require(top[1] <= (192 if master else 64)*1024*1024)
        one(top, b"ftyp")
        media = one(top, b"mdat")
        require(media[1] > media[0])
        moov = one(top, b"moov")
        require(all(k not in (b"rmra", b"cmov", b"mvex") for k, _ in atoms(f, *moov)))
        mdia = one(one(moov, b"trak"), b"mdia")
        require(part(one(mdia, b"hdlr"), 4, 8) == b"vide")
        mdhd = one(mdia, b"mdhd")
        v = part(mdhd, 1)[0]
        require(v in (0, 1))
        scale, = struct.unpack(">I", part(mdhd, 4, 20 if v else 12))
        minf = one(mdia, b"minf")
        dref = one(one(minf, b"dinf"), b"dref")
        require(part(dref, 4, 4) == b"\0\0\0\1")
        refs = list(atoms(f, dref[0]+8, dref[1]))
        require(len(refs) == 1 and refs[0][0] in (b"url ", b"alis")
                and part(refs[0][1], 4) == b"\0\0\0\1", "仅支持内嵌视频")
        stbl = one(minf, b"stbl")
        stsd = one(stbl, b"stsd")
        require(part(stsd, 4, 4) == b"\0\0\0\1")
        entries = list(atoms(f, stsd[0]+8, stsd[1]))
        require(len(entries) == 1)
        codec, sample = entries[0]
        require(codec == (b"hvc1" if master else b"avc1"), "视频编码不匹配")
        require(part(sample, 2, 6) == b"\0\1")
        dims = struct.unpack(">HH", part(sample, 4, 24))
        require(dims == ((512,512) if compact else (2048, 2048) if master else (640, 1280)), "视频尺寸不匹配")
        table = one(stbl, b"stts")
        count, = struct.unpack(">I", part(table, 4, 4))
        require(1 <= count <= frames and scale > 0)
        durations = list(struct.iter_unpack(">II", part(table, count*8, 8)))
        require(sum(n for n, _ in durations) == frames and all(d*24 == scale for _, d in durations),
                "视频帧数或帧率不匹配")
        require(int.from_bytes(part(one(stbl, b"stsz"), 4, 8), "big") == frames)


def validate(path, book, variant=None):
    require(variant in (None, "mac-standard", "windows-standard"))
    clips = book["clips"]
    states = book["states"]
    require(1 <= len(clips) <= 128 and states.get("idle") in clips)
    require(set(states.values()) <= clips.keys())
    require(set(book.get("replacements",{}).values()) <= clips.keys())
    used = set()
    links = []
    posters = set()
    directions = set()
    for title, spec in clips.items():
        cut = spec["film"]
        name = cut["id"]
        require(re.fullmatch("[a-z0-9_-]{1,48}", name) and 0 < len(title) <= 80)
        n = spec["frames"]
        require(type(n) is int and 2 <= n <= 720 and spec["fps"] == 24)
        require(type(spec.get("system", False)) is bool)
        require(type(cut.get("facesRight", False)) is bool)
        require(spec["poster"] == "posters/"+name+".png")
        posters.add(spec["poster"])
        for master, filename in ((False, spec["file"]), (True, cut["master"])):
            require(filename == "films/"+name+(".mov" if master else ".mp4") and filename not in used)
            if variant and (master or variant=="mac-standard"):
                continue
            used.add(filename)
            track(path/filename, master, n)

        require(cut["native"] == "films/"+name+"-small.mov" and cut["native"] not in used)
        if variant != "windows-standard":
            used.add(cut["native"])
            track(path/cut["native"], True, n, compact=True)
        require(cut["mask"] == "films/"+name+".mask")
        used.add(cut["mask"])
        mask=path/cut["mask"]
        require(mask.is_file() and not mask.is_symlink() and mask.stat().st_size==1152*n, "点击区域与帧数不符")

        def pair(v):
            return isinstance(v, list) and len(v) == 2 and all(type(i) is int for i in v)

        for field in ("sustain", "travelFrames"):
            if field in cut:
                v = cut[field]
                require(pair(v) and 0 <= v[0] < v[1] <= n)
        if "gazeIndex" in cut:
            index = cut["gazeIndex"]
            require(type(index) is int and 0 <= index < 16 and index not in directions, "注视方向无效或重复")
            require(spec.get("system") is True and "sustain" in cut and "travelFrames" not in cut,
                    "注视动画需要独立持续片段")
            directions.add(index)
        matches = cut.get("gazeJoins", [])
        require(isinstance(matches, list) and len(matches) <= 2*n)
        if matches:
            require("gazeIndex" in cut)
            require(all(isinstance(row,list) and len(row)==3 and all(type(x) is int for x in row)
                        for row in matches))
            require(matches == sorted(matches) and len({(a,b) for a,b,_ in matches}) == len(matches))
            for frame, direction, dest in matches:
                require(0 <= frame < n and abs(direction-cut["gazeIndex"]) in (1,15))
                links.append((direction,dest))
        joins = cut.get("exits", [])
        require(len(joins) <= n and all(pair(v) and 0 <= v[0] < v[1] < n for v in joins))
        require(len({v[0] for v in joins}) == len(joins))
        require(joins == sorted(joins))
        require(("travelFrames" in cut)==(spec.get("travel") is not None))
        require("travelFrames" not in cut or "facesRight" in cut)
        if "stride" in cut:
            samples=cut["stride"]
            require(2<=len(samples)<=n and all(pair(p) for p in samples))
            start,end=cut["travelFrames"]
            require(samples[0]==[start,0] and samples[-1][0]==end-1 and 1<=samples[-1][1]<=8000)
            require(all(a[0]<b[0] and a[1]<=b[1] for a,b in zip(samples,samples[1:])))
        if "opposite" in cut:
            pairings=[s["film"] for s in clips.values() if s["film"]["id"]==cut["opposite"]]
            require(len(pairings)==1 and pairings[0].get("opposite")==name
                    and pairings[0]["facesRight"] != cut["facesRight"])
        require(type(cut.get("restFrames", [])) is list)
        require(all(type(i) is int and 0 <= i < n for i in cut.get("restFrames", [])))
    require(used == {p.relative_to(path).as_posix() for p in path.rglob("*") if p.suffix in (".mov",".mp4",".mask")})
    require(not directions or directions == set(range(16)), "动态注视需要完整的十六个方向")
    spans = {s["film"]["gazeIndex"]:s["film"]["sustain"] for s in clips.values()
             if "gazeIndex" in s["film"]}
    require(all(d in spans and 0 < f < spans[d][1] for d,f in links), "相邻注视衔接帧无效")
    return posters
