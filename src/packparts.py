"""Platform packs and content-addressed optional tracks. Never modify a signed bundle."""

import hashlib
import json
import shutil
import stat
import zipfile

import characters as c
import film_pack


def stamp(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def require(ok, message="资源与当前角色不匹配"):
    if not ok:
        raise ValueError(message)


def files(root):
    out = {}
    for p in sorted(root.rglob("*")):
        require(not p.is_symlink(), "不能导入符号链接")
        if p.is_file() and p.name != c.SUMS and not p.name.startswith("."):
            out[c.safe_name(p.relative_to(root).as_posix())] = c.digest(p)
    return out


def checked(root):
    sums = c.read(root / c.SUMS)
    require(isinstance(sums, dict) and files(root) == sums, "资源文件校验失败")
    return sums


def extract(archive, directory):
    require(archive.stat().st_size <= c.MAX_BYTES)
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        require(len(entries) <= 2048 and sum(x.file_size for x in entries) <= c.MAX_BYTES)
        seen = set()
        for entry in entries:
            name = c.safe_name(entry.filename)
            require(not stat.S_ISLNK(entry.external_attr >> 16) and name.casefold() not in seen)
            require(
                entry.file_size
                <= (192 if name.endswith(".mov") else 64 if name.endswith(".mp4") else 32) * 1048576
            )
            seen.add(name.casefold())
            p = directory / name
            p.parent.mkdir(parents=True, exist_ok=True)
            with z.open(entry) as src, p.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    return checked(directory)


def split(source, dest, target, variant="mac-standard"):
    """Only a verified legacy pack can supply bytes. New archives have no classic tree."""
    m = c.metadata(source)
    require(m.get("motionFormat") == 2 and variant in ("mac-standard", "windows-standard"))
    origin = m["version"]
    book = c.read(source / "pet-plus.json")
    sums = c.read(source / c.SUMS)
    base = dest / "standard"
    groups = {"hd": {}, "web": {}}
    for key, h in sums.items():
        c.safe_name(key)
        if key.startswith("classic/") or key == c.META:
            continue
        src = source / key
        require(not src.is_symlink() and src.resolve().is_relative_to(source.resolve()))
        if key.endswith("-small.mov"):
            if variant == "windows-standard":
                continue
            part = "standard"
        elif key.endswith(".mov"):
            part = "hd"
        elif key.endswith(".mp4"):
            part = "standard" if variant == "windows-standard" else "web"
        else:
            part = "standard"
        out = dest / part / key
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, out)
        require(c.digest(out) == h, "原始资源不完整")
        if part != "standard":
            groups[part][key] = h
    groups = {k: v for k, v in groups.items() if v}
    m.update(
        version=target,
        sourceVersion=origin,
        distribution=variant,
        components=groups,
        timeline=stamp(book),
        distributionSchema=1,
    )
    c.put(base / c.META, m)
    c.put(base / c.SUMS, files(base))
    for k, group in groups.items():
        out = dest / k
        c.put(out / "part.json", dict(id=m["id"], version=target, component=k, timeline=m["timeline"]))
        c.put(out / c.SUMS, files(out))
        validate_part(base, out)
    return m


def validate_part(base, path):
    meta = c.metadata(base)
    part = c.read(path / "part.json")
    k = part["component"]
    book = c.read(base / "pet-plus.json")
    require(
        k in ("web", "hd")
        and part == dict(id=meta["id"], version=meta["version"], component=k, timeline=stamp(book))
        and meta.get("timeline") == part["timeline"]
    )
    want = {
        spec["film"]["master"] if k == "hd" else spec["file"]: spec["frames"]
        for spec in book["clips"].values()
    }
    actual = checked(path)
    del actual["part.json"]
    require(actual == meta["components"][k] and set(actual) == set(want))
    for filename, n in want.items():
        film_pack.track(path / filename, k == "hd", n)
    return k


def part_dir(role, v, part):
    c.version(v)
    require(part in ("web", "hd"))
    return c.base_path(role) / "parts" / v / part


def place_part(base, folder):
    k = validate_part(base, folder)
    m = c.metadata(base)
    dest = part_dir(m["id"], m["version"], k)
    for parent in (dest.parent, dest.parent.parent, dest.parent.parent.parent):
        require(not parent.is_symlink(), "无效的附加资源路径")
    require(dest.resolve().is_relative_to((c.support() / "characters").resolve()))
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        if dest.is_symlink():
            raise ValueError("无效的附加资源目录")
        try:
            validate_part(base, dest)
            return k
        except (ValueError, KeyError, OSError):
            old = folder.parent / ("replaced-" + k)
            dest.rename(old)
            try:
                folder.rename(dest)
            except BaseException:
                old.rename(dest)
                raise
    else:
        folder.rename(dest)
    return k


def video(root, filename):
    c.safe_name(filename)
    file = (root / filename).resolve()
    require(root.resolve() in file.parents)
    if file.is_file():
        return file
    m = c.metadata(root)
    kind = "web" if filename.endswith(".mp4") else "hd"
    require(filename in m["components"][kind])
    directory = part_dir(m["id"], m["version"], kind)
    p = (directory / filename).resolve()
    require(
        directory.resolve() in p.parents
        and not directory.is_symlink()
        and p.is_file()
        and directory.resolve().is_relative_to((c.support() / "characters").resolve())
    )
    return p


def archive(root, out):
    sums = checked(root)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w") as z:
        for name in sorted([*sums, c.SUMS]):
            zi = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            zi.external_attr = 0o100644 << 16
            with (root / name).open("rb") as f, z.open(zi, "w") as dest:
                shutil.copyfileobj(f, dest, 1024 * 1024)
    return dict(file=out.name, bytes=out.stat().st_size, sha256=c.digest(out), manifest=stamp(sums))
