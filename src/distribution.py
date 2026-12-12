"""Signed catalogs, resumable transfers and guided Mac updates."""

import base64
import json
import os
import plistlib
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import characters as c
from packparts import require

HERE = Path(__file__).resolve().parent
PLAYER = "0.7.0"
PLATFORM = "macos-arm64"
BASE = f"https://github.com/{c.REPO}/releases/download/"
REMOTE = f"https://raw.githubusercontent.com/{c.REPO}/main/characters/"
PIN = (
    HERE / "index-070.json"
    if (HERE / "index-070.json").exists()
    else HERE.parent / "characters/index-070.json"
)


def verified(payload, signature):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "signature"
        p.write_bytes(base64.b64decode(signature, validate=True))
        res = subprocess.run(
            [
                "/usr/bin/openssl",
                "dgst",
                "-sha256",
                "-verify",
                str(HERE / "catalog-key.pem"),
                "-signature",
                str(p),
            ],
            input=payload,
            capture_output=True,
        )
        require(res.returncode == 0, "更新目录签名无效，已保留本地文件")
    doc = json.loads(payload)
    require(doc["platform"] == PLATFORM and doc["schemaVersion"] == 2, "更新目录平台或格式不匹配")
    require(c.version(doc["minimumPlayer"]) <= c.version(PLAYER), "请先更新桌宠应用")
    return doc


def fetch(url, limit=262144):
    with urlopen(Request(url, headers={"User-Agent": "CodexPetPlus/" + PLAYER}), timeout=18) as f:
        data = f.read(limit + 1)
        require(len(data) <= limit)
        return data


def signed(name):
    data = fetch(REMOTE + name)
    sig = fetch(REMOTE + name + ".sig", 4096).strip()
    return verified(data, sig), dict(body=base64.b64encode(data).decode(), signature=sig.decode())


def catalog(refresh=False):
    cache = c.support() / "updates/roles-070.json"
    if refresh:
        doc, pair = signed("index-070.json")
        prev = catalog()
        incoming = {c.role_id(item["id"]): item for item in doc["characters"]}
        require(set(prev) <= set(incoming) and len(incoming) == len(doc["characters"]))
        for role, r in incoming.items():
            for k in ("standard", "hd", "web"):
                file_for(packages(r, k))
            before = prev.get(role)
            if before:
                require(c.version(r["version"]) >= c.version(before["version"]), "目录版本过旧")
                if r["version"] == before["version"]:
                    require(r["components"] == before["components"], "已拒绝同版本内容变更")
        c.put(cache, pair)
    else:
        doc = c.read(PIN)
        if cache.is_file():
            try:
                item = c.read(cache)
                doc = verified(base64.b64decode(item["body"]), item["signature"])
            except (OSError, ValueError, KeyError, TypeError):
                pass
    return {c.role_id(x["id"]): x for x in doc["characters"]}


def packages(r, kind):
    v = r["version"]
    c.version(v)
    name = c.role_id(r["id"])
    tag = f"pack-{name}-v{v}"
    suffix = {"standard": "-mac.petpack", "web": "-web.petpart", "hd": "-hd.petpart"}[kind]
    a = r["components"][kind]
    require(a["file"] == name + "-" + v + suffix and a["url"] == BASE + tag + "/" + a["file"])
    return a


def check_app():
    doc, pair = signed("macos.json")
    info = app_asset(doc)
    c.put(c.support() / "updates/mac.json", pair)
    return info


def app_asset(doc):
    v = doc["version"]
    require(c.version(v) >= c.version(PLAYER), "发行目录版本过旧")
    a = doc["asset"]
    file_for(a)
    require(
        a["file"] == f"Codex-Pet-Plus-{v}-macOS-arm64.dmg"
        and a["url"] == BASE + "v" + v + "/" + a["file"]
    )
    return dict(a, version=v, notes=doc.get("notes", "")[:1500], newer=c.version(v) > c.version(PLAYER))


def cache_dir():
    return c.support() / "downloads-043"


def file_for(a):
    require(re.fullmatch("[0-9a-f]{64}", a["sha256"]) and 0 < a["bytes"] <= c.MAX_BYTES)
    return cache_dir() / (a["sha256"] + ".part")


def progress(msg):
    print("PROGRESS " + msg, flush=True)


def download(a, report=progress, opener=urlopen):
    p = file_for(a)
    p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not p.is_symlink())
    total = a["bytes"]
    if p.exists() and p.stat().st_size > total:
        p.unlink()
    n = p.stat().st_size if p.exists() else 0
    require(
        shutil.disk_usage(p.parent).free > 2 * total - n + 16 * 1048576,
        "可用空间不足，请为下载及解压留出空间",
    )
    flag = p.with_suffix(".stop")
    # No overlapping workers (the service holds maintenance.lock). Ignore a stop
    # left by a cancelled or interrupted job before a new transfer begins.
    flag.unlink(missing_ok=True)

    dst = None

    def control():
        if flag.exists():
            cancel = flag.read_text().strip() == "cancel"
            if cancel:
                if dst is not None and not dst.closed:
                    dst.close()
                p.unlink(missing_ok=True)
            flag.unlink(missing_ok=True)
            raise ValueError("已取消下载" if cancel else "已暂停，点继续即可恢复")

    if n < total:
        headers = {"User-Agent": "CodexPetPlus/" + PLAYER, "Accept-Encoding": "identity"}
        if n:
            headers["Range"] = f"bytes={n}-"
        try:
            stream = opener(Request(a["url"], headers=headers), timeout=30)
        except HTTPError as e:
            if n and e.code == 416:
                p.unlink(missing_ok=True)
                return download(a, report, opener)
            raise
        with stream as src:
            if src.status == 206:
                require(
                    src.headers.get("Content-Range") == f"bytes {n}-{total - 1}/{total}",
                    "续传范围有误，请取消后重试",
                )
            else:
                require(src.status == 200, "下载响应异常")
                n = 0
            start = time.monotonic()
            last = 0
            with p.open("ab" if n else "wb") as dst:
                control()
                while chunk := src.read(256 * 1024):
                    control()
                    require(dst.tell() + len(chunk) <= total, "超出目录标注的文件大小")
                    dst.write(chunk)
                    now = time.monotonic()
                    if now - last >= 0.35 or dst.tell() == total:
                        rate = (dst.tell() - n) / max(0.05, now - start)
                        report(
                            f"{dst.tell() / total * 100:.1f}%  ·  {dst.tell() / 1048576:.1f} / {total / 1048576:.1f} MiB  ·  {rate / 1048576:.1f} MiB/s"
                        )
                        last = now
    control()
    require(p.stat().st_size == total, "下载未完成，重试将继续")
    report("正在校验下载文件…")
    if c.digest(p) != a["sha256"]:
        p.unlink(missing_ok=True)
        raise ValueError("下载内容校验失败，已清除损坏分片")
    return p


def inspect_dmg(p, v):
    def run(args):
        return subprocess.run(args, check=True, capture_output=True, timeout=120).stdout

    run(["/usr/bin/hdiutil", "verify", str(p)])
    with tempfile.TemporaryDirectory() as td:
        run(["/usr/bin/hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", td, str(p)])
        try:
            app = Path(td) / "Codex Pet Plus.app"
            require(app.is_dir() and not app.is_symlink())
            info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
            require(
                info["CFBundleIdentifier"] == "local.cartethyia.petplus"
                and info["CFBundleShortVersionString"] == v
            )
            run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)])
        finally:
            run(["/usr/bin/hdiutil", "detach", td])


def app_asset_from_cache():
    pair = c.read(c.support() / "updates/mac.json")
    info = app_asset(verified(base64.b64decode(pair["body"]), pair["signature"]))
    return info


def get_app():
    info = app_asset_from_cache()
    require(info["newer"], "已是最新正式版")
    p = download(info)
    dmg = p.parent / info["file"]
    os.replace(p, dmg)
    progress("正在核对磁盘映像、应用版本与本地签名…")
    inspect_dmg(dmg, info["version"])
    return str(dmg)
