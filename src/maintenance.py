"""Mac library service. Invoked outside the GUI and never on the Codex hook path."""

import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import characters as c
import distribution as dist
import packparts as pp
import vault
from packparts import require

HOME = c.support()
LIB = HOME / "characters"


def size(root):
    return (
        sum(p.stat().st_size for p in root.rglob("*") if not p.is_symlink() and p.is_file())
        if root.is_dir() and not root.is_symlink()
        else 0
    )


def has(p):
    return p.is_file() and not p.is_symlink()


def record(role):
    return dist.catalog()[c.role_id(role)]


def profile_list():
    return sorted(
        p.name
        for p in (HOME / "profiles").glob("*")
        if not p.is_symlink() and has(p / "config.json") and vault.PROFILE.fullmatch(p.name)
    )


def prepared(role, part):
    r = record(role)
    return dist.packages(r, part)


def inventory():
    roles = []
    for role, entry in dist.catalog().items():
        base = c.latest_root(role)
        try:
            m = c.metadata(base) if has(base / c.META) else None
        except (ValueError, OSError, KeyError, TypeError):
            m = None
        v = m["version"] if m else ""
        parts = {}
        for k in ("standard", "hd", "web"):
            a = dist.packages(entry, k)
            folder = base if k == "standard" else pp.part_dir(role, v or entry["version"], k)
            tmp = dist.file_for(a)
            installed = size(folder) if m else 0
            if k != "standard" and not has(folder / "part.json"):
                installed = 0
            parts[k] = dict(
                bytes=a["bytes"], installed=installed, partial=tmp.stat().st_size if has(tmp) else 0
            )
        roles.append(
            dict(
                id=role,
                name=entry["name"],
                current=v,
                available=entry["version"],
                parts=parts,
                upgrade=bool(v and c.version(v) < c.version(entry["version"])),
            )
        )
    return dict(
        roles=roles,
        cache=size(dist.cache_dir()),
        profiles=profile_list(),
        personal=size(HOME / "profiles")
        + sum(p.stat().st_size for p in HOME.glob("reminders.sqlite3*") if has(p)),
        managed=size(LIB),
        builtin=size(c.bundled()),
        runtime=size(HOME / "runtime"),
        app=size(c.HERE.parent.parent) if c.HERE.name == "Resources" else 0,
        free=shutil.disk_usage(HOME).free,
    )


def guard_path(p, parent):
    require(
        not p.is_symlink()
        and p.resolve().is_relative_to(parent.resolve())
        and p.resolve() != parent.resolve()
        and p.resolve().is_relative_to(HOME.resolve()),
        "目录不属于桌宠，已跳过",
    )
    return p


def retire(p, parent):
    guard_path(p, parent)
    if not p.exists():
        return
    if sys.platform == "darwin" and os.getenv("PET_PLUS_TEST_DISPOSABLE") != "1":
        subprocess.run(["/usr/bin/trash", str(p)], check=True, capture_output=True)
    elif p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()


def old_info(path, rec):
    return (
        has(path / c.SUMS)
        and has(path / c.META)
        and not path.is_symlink()
        and pp.stamp(c.read(path / c.SUMS)) == rec["sourceManifest"]
        and c.metadata(path)["id"] == rec["id"]
        and c.metadata(path)["version"] == rec["sourceVersion"]
    )


def safe_slot(role):
    slot = c.base_path(role)
    require(not LIB.is_symlink())
    guard_path(slot, LIB)
    for x in ("versions", "parts", "receipts"):
        guard_path(slot / x, slot)
    return slot


def verify_standard(base, r=None):
    sums = pp.checked(base)
    m = c.validate(base)
    if r:
        require(
            (m["id"], m["version"]) == (r["id"], r["version"])
            and pp.stamp(sums) == r["components"]["standard"]["manifest"]
            and m.get("timeline") == r["timeline"],
            "标准资源与发布清单不一致",
        )
    return m


def check_player(base):
    # Verify real frames before switching a managed pack. The helper is bundled and signed.
    helper = c.HERE.parent / "MacOS/pet-preview-check"
    if helper.is_file():
        subprocess.run([str(helper), str(base)], capture_output=True, check=True, timeout=45)


def old_references(role, old, new):
    for name in profile_list():
        base = vault.profile(name) / "characters" / role
        for kind in ("history", "memory"):
            file = base / (kind + ".json")
            if not has(file):
                continue
            rows = c.read(file)
            changed = False
            for r in rows:
                for i, raw in enumerate(r.get("art") or []):
                    path = Path(raw)
                    if path.parent.name == "portraits" and old in path.parents:
                        dest = new / "portraits" / path.name
                        if not has(dest) or (has(path) and c.digest(dest) != c.digest(path)):
                            require(has(path), "旧配图尚未迁移")
                            dest = base / "stickers" / (c.digest(path) + ".png")
                            dest.parent.mkdir(exist_ok=True, parents=True)
                            if not dest.exists():
                                shutil.copyfile(path, dest)
                        r["art"][i] = str(dest)
                        changed = True
            if changed:
                previous = HOME / "backup/043" / name / role / file.name
                if not previous.exists():
                    previous.parent.mkdir(exist_ok=True, parents=True)
                    shutil.copyfile(file, previous)
                c.put(file, rows)


def install_base(folder, rec=None, repair=False):
    meta = verify_standard(folder, rec)
    role = meta["id"]
    v = meta["version"]
    slot = safe_slot(role)
    target = slot / "versions" / v
    old = c.latest_root(role)
    if has(old / c.META):
        before = c.metadata(old)
        require(c.version(before["version"]) <= c.version(v), "已安装较新版本")
        if before["version"] == v:
            if not repair:
                require(pp.checked(old) == c.read(folder / c.SUMS), "同一版本的资源发生冲突")
                return role
            require(rec is not None and target == old, "内置资源损坏，请使用原安装包修复应用")
    check_player(folder)
    target.parent.mkdir(parents=True, exist_ok=True)
    guard_path(target, slot)
    if target.exists():
        if repair:
            require(
                rec
                and has(target / c.SUMS)
                and pp.stamp(c.read(target / c.SUMS)) == rec["components"]["standard"]["manifest"]
            )
            # Move the broken directory aside, then activate or restore it.
            broken = target.parent / (".repair-" + v)
            require(not broken.exists())
            target.rename(broken)
            try:
                folder.rename(target)
            except BaseException:
                broken.rename(target)
                raise
            retire(broken, slot)
        else:
            require(pp.checked(target) == c.read(folder / c.SUMS), "目标版本已存在且内容有冲突")
    else:
        folder.rename(target)
    if old != target and has(old / c.META):
        old_references(role, old, target)
    if rec:
        c.put(
            slot / "receipts" / (v + ".json"),
            dict(version=v, manifest=rec["components"]["standard"]["manifest"]),
        )
    c.put(slot / "current.json", dict(version=v))
    (slot / "use-classic").unlink(missing_ok=True)
    return role


def preferences():
    return [c.read(vault.profile(n) / "config.json") for n in profile_list()]


def hd_preferred(role):
    return any(
        (cfg.get("fullResolutionByRole") or {}).get(role, cfg.get("fullResolution", False))
        for cfg in preferences()
    )


def preserve_index(role):
    # Pointers suffice for a rollback with a user's previous app and packs.
    for name in ["current.json", "use-classic"]:
        path = safe_slot(role) / name
        dest = HOME / "backup/043/characters" / role / name
        if has(path) and not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)


def legacy(source, rec, mode):
    role = rec["id"]
    require(old_info(source, rec), "请选择匹配的 0.4.2 角色目录或旧应用")
    require(mode in ("migrate", "all", "hd", "web"))
    require(shutil.disk_usage(LIB).free > size(source) + 16 * 1048576, "磁盘空间不足，原角色已保留")
    pp.checked(source)
    with tempfile.TemporaryDirectory(dir=LIB, prefix=".cpp-stage-") as tmp:
        work = Path(tmp)
        pp.split(source, work, rec["version"])
        verify_standard(work / "standard", rec)
        if mode == "migrate":
            check_player(work / "standard")
            extras = ["hd"] if hd_preferred(role) else []
            if (HOME / "web-used" / role).exists() or has(HOME / "web-used"):
                extras.append("web")
        else:
            extras = ["hd", "web"] if mode == "all" else [mode]
        if mode not in ("migrate", "all"):
            require(c.metadata(c.latest_root(role))["version"] == rec["version"])
        for k in extras:
            pp.place_part(work / "standard", work / k)
        if mode in ("migrate", "all"):
            install_base(work / "standard", rec)
        return role


def legacy_catalog():
    # Splitting 0.4.2 assets offline must reproduce the exact 0.4.3 manifest.
    # It cannot manufacture newer animation frames or silently fetch them.
    return c.read(dist.PIN.with_name("index-043.json"))["characters"]


def migrate():
    result = []
    issues = []
    for r in legacy_catalog():
        role = r["id"]
        slot = safe_slot(role)
        # A process might have stopped after staging a replacement for a corrupt version.
        for tmp in (slot / "versions").glob(".repair-*"):
            target = tmp.with_name(tmp.name.removeprefix(".repair-"))
            if not c.VERSION.fullmatch(target.name) or tmp.is_symlink():
                continue
            if not target.exists():
                tmp.rename(target)
            elif (
                has(target / c.SUMS)
                and has(tmp / c.SUMS)
                and pp.checked(target) == c.read(tmp / c.SUMS)
            ):
                check_player(target)
                retire(tmp, slot)
        src = slot / "versions" / r["sourceVersion"]
        if not slot.is_dir():
            continue
        try:
            current = c.latest_root(role)
            if src.is_dir() and old_info(src, r) and current == src:
                preserve_index(role)
                legacy(src, r, "migrate")
                result.append(role)
            active = c.latest_root(role)
            if has(active / c.META) and c.metadata(active).get("distribution"):
                if has(slot / "use-classic"):
                    preserve_index(role)
                (slot / "use-classic").unlink(missing_ok=True)
        except Exception:
            issues.append(r["name"])
    return dict(migrated=result, issues=issues)


def cleanup():
    # The running UI acknowledges the switch first. Never remove a sole readable copy.
    retired = []
    # Newer official packs have a receipt. Never infer ownership from a folder name.
    for rec in dist.catalog().values():
        role = rec["id"]
        slot = safe_slot(role)
        current = c.latest_root(role)
        for receipt in (slot / "receipts").glob("*.json"):
            if not has(receipt) or not c.VERSION.fullmatch(receipt.stem):
                continue
            prev = receipt.stem
            folder = guard_path(slot / "versions" / prev, slot)
            if folder == current or not folder.exists() or not has(current / c.META):
                continue
            if c.version(c.metadata(current)["version"]) < c.version(prev):
                continue
            if (
                c.metadata(folder)["id"] != role
                or pp.stamp(pp.checked(folder)) != c.read(receipt)["manifest"]
            ):
                continue
            if c.metadata(current)["version"] != rec["version"]:
                continue
            verify_standard(current, rec)
            check_player(current)
            old_references(role, folder, current)
            for k in ("hd", "web"):
                part = pp.part_dir(role, prev, k)
                if part.exists() and prev != rec["version"]:
                    pp.validate_part(folder, part)
                    retire(part, slot)
            retire(folder, slot)
            receipt.unlink()
            retired.append(role)
    for rec in c.read(dist.PIN)["characters"]:
        role = rec["id"]
        slot = safe_slot(role)
        src = slot / "versions" / rec["sourceVersion"]
        if not src.is_dir() or not old_info(src, rec):
            continue
        new = c.latest_root(role)
        if new == src or not has(new / c.META):
            continue
        if c.metadata(new)["version"] != rec["version"]:
            continue
        verify_standard(new, rec)
        check_player(new)
        pp.checked(src)
        if hd_preferred(role) and not pp.part_dir(role, rec["version"], "hd").is_dir():
            continue
        old_references(role, src, new)
        retire(src, slot)
        retired.append(role)
    return dict(retired=retired)


def install_file(path, rec=None, kind=None, repair=False):
    with tempfile.TemporaryDirectory(dir=LIB, prefix=".cpp-stage-") as tmp:
        folder = Path(tmp) / "data"
        pp.extract(path, folder)
        if has(folder / "part.json"):
            obj = c.read(folder / "part.json")
            role = c.role_id(obj["id"])
            safe_slot(role)
            require(kind is None or (obj["component"] == kind and rec["id"] == role))
            part = pp.place_part(c.latest_root(role), folder)
            return dict(id=role, part=part)
        m = c.metadata(folder)
        require(kind is None or (kind == "standard" and rec["id"] == m["id"]))
        if not m.get("distribution"):
            if m["id"] in dist.catalog():
                original = next(r for r in legacy_catalog() if r["id"] == m["id"])
                return dict(id=legacy(folder, original, "all"))
            return dict(id=c.install(path)["id"])
        if not rec and m["id"] in dist.catalog():
            rec = record(m["id"])
        return dict(id=install_base(folder, rec, repair))


def remove(role, kind):
    record(role)
    base = c.latest_root(role)
    info = c.metadata(base)
    slot = safe_slot(role)
    require(info.get("distribution") == "mac-standard", "只可移除由桌宠管理的资源")
    if kind == "standard":
        require(role != "cartethyia" and base.parent == slot / "versions", "卡提是内置角色")
        require(c.read(slot / "current.json")["version"] == info["version"])
        old_references(role, base, Path("/__missing_pet_pack__"))
        retire(base, slot)
        (slot / "current.json").unlink(missing_ok=True)
    for k in ["web", "hd"] if kind == "standard" else [kind]:
        p = pp.part_dir(role, info["version"], k)
        retire(p, slot)
    return dict(id=role)


def diagnose(role):
    home = Path(os.getenv("CODEX_HOME", Path.home() / ".codex"))
    try:
        import tomllib

        cfg = tomllib.loads((home / "config.toml").read_text())
        enabled = cfg.get("plugins", {}).get("pet-plus@cartethyia-local", {}).get("enabled", True)
        registered = (
            enabled
            and "cartethyia-local" in cfg.get("marketplaces", {})
            and "pet-plus@cartethyia-local" in cfg.get("plugins", {})
        )
    except (OSError, ValueError, ImportError):
        registered = False
    cache = home / "plugins/cache/cartethyia-local/pet-plus"
    plugin = registered and any(cache.glob("*/.codex-plugin/plugin.json"))
    rows = {
        "插件注册": "已注册" if plugin else "请检查插件注册及启用状态",
        "本地事件接口": "已建立" if (HOME / "events.sock").is_socket() else "未检测到",
        "审批事件": "尚未验证",
    }
    event = HOME / "event-health.json"
    if has(event):
        health = c.read(event)
        rows["近期事件"] = (
            time.strftime("%m-%d %H:%M:%S", time.localtime(health["seen"]))
            + " · "
            + ("Hook" if health["hook"] else "会话记录")
        )
        if health.get("approval"):
            rows["审批事件"] = "曾收到 · " + time.strftime(
                "%m-%d %H:%M", time.localtime(health["approval"])
            )
    else:
        rows["近期事件"] = "尚未验证"
    try:
        base = c.latest_root(role)
        if has(base / c.META):
            m = verify_standard(base)
            for k in ("hd", "web"):
                part = pp.part_dir(role, m["version"], k)
                if part.exists():
                    pp.validate_part(base, part)
            rows["角色资源"] = "完整 · " + m["version"]
        else:
            rows["角色资源"] = "外部图集"
    except Exception:
        rows["角色资源"] = "需要修复"
    return dict(rows=rows)


def perform(op, *args):
    if op == "inventory":
        return inventory()
    if op == "diagnose":
        return diagnose(*args)
    if op == "migrate":
        return migrate()
    if op == "cleanup":
        return cleanup()
    if op == "import":
        return install_file(Path(args[0]))
    if op == "reuse":
        role, kind, path = args
        folder = Path(path)
        if folder.suffix == ".app":
            folder = folder / "Contents/Resources/pets" / role
        old=next((r for r in legacy_catalog() if r["id"]==role),None)
        require(old and c.metadata(c.latest_root(role))["version"]==old["version"],
                "旧资源缺少本版互动动画，请在角色库下载匹配版本。")
        return dict(id=legacy(folder, old, kind), part=kind)
    if op == "download":
        role, k, repair = args
        rec = record(role)
        if k != "standard":
            require(c.metadata(c.latest_root(role))["version"] == rec["version"], "请先更新标准资源")
        a = dist.packages(rec, k)
        p = dist.download(a)
        dist.progress("检查动作及兼容性…")
        result = install_file(p, rec, k, repair == "repair")
        p.unlink(missing_ok=True)
        return result
    if op == "remove":
        return remove(*args)
    if op == "clean":
        cache = dist.cache_dir()
        guard_path(cache, HOME)
        for f in cache.glob("*"):
            if re.fullmatch(
                r"[0-9a-f]{64}\.(?:part|stop)|Codex-Pet-Plus-[0-9.]+-macOS-arm64\.dmg", f.name
            ) and has(f):
                f.unlink()
        return {}
    if op == "refresh":
        dist.catalog(True)
        return inventory()
    if op == "check-app":
        return dist.check_app()
    if op == "get-app":
        return dict(file=dist.get_app())
    if op == "profiles":
        return {
            n: vault.known(vault.profile(n), c.read(vault.profile(n) / "config.json"))
            for n in profile_list()
        }
    if op == "export":
        return vault.export(*args[:-1], Path(args[-1]))
    if op == "inspect":
        return vault.summary(vault.inspect(Path(args[0]))[0])
    if op == "restore":
        return vault.restore(Path(args[0]), args[1], args[2] == "tasks")
    raise ValueError("未知操作")


def main(op, *args):
    os.umask(0o077)
    LIB.mkdir(exist_ok=True, parents=True)
    if op in ("pause", "cancel"):
        role, k = args
        a = prepared(role, k) if role != "app" else dist.app_asset_from_cache()
        p = dist.file_for(a)
        p.parent.mkdir(exist_ok=True, parents=True)
        stop = p.with_suffix(".stop")
        stop.write_text(op)
        if op == "cancel":
            p.unlink(missing_ok=True)
        return {}
    if op in ("inventory", "profiles", "inspect", "diagnose"):
        return perform(op, *args)
    with (HOME / "maintenance.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("其他窗口正在管理资源，请稍后重试")
        # Only discard incomplete staging folders created by this service.
        if op == "migrate":
            for p in LIB.glob(".cpp-stage-*"):
                if re.fullmatch(r"\.cpp-stage-[\w-]{8}", p.name) and p.is_dir() and not p.is_symlink():
                    shutil.rmtree(guard_path(p, LIB))
        return perform(op, *args)


if __name__ == "__main__":
    try:
        print(json.dumps(main(*sys.argv[1:]), ensure_ascii=False))
    except Exception as e:
        if isinstance(e, ValueError) and type(e) is ValueError:
            msg = str(e)
        elif isinstance(e, zipfile.BadZipFile):
            msg = "文件损坏或格式不符"
        elif isinstance(e, FileNotFoundError):
            msg = "找不到所需文件，请检查资源是否已安装"
        elif isinstance(e, (OSError, TimeoutError)):
            msg = "连接或读写失败，请检查网络、磁盘空间和权限后重试"
        else:
            msg = "无法完成操作，请核对版本、格式和完整性"
        print(msg, file=sys.stderr)
        sys.exit(1)
