"""Explicit local, portable profile snapshots. Credential stores are never opened."""

import contextlib
import hashlib
import json
import os
import re
import sqlite3
import stat
import tempfile
import time
import uuid
import zipfile
from pathlib import Path

import characters as c
import reminders
import bond
from packparts import require

PROFILE = re.compile(r"[A-Za-z0-9_-]{1,48}")
SETTINGS = set(
    """size chat whispers notifications sound muted focus localTime snap voiceWhisper
voiceNotice voiceTodo volume minutes quietStart quietEnd roaming asleep voiceChat gravity rebound
friction throwForce lockScreen replyArt artLimit automaticQuota dreams hideFullscreen budgetUsd
offlineLines receiptOn interfaceLanguage placement trackCost shortcut pack pendingPackRestore fullResolution fullResolutionByRole""".split()
)
ROLE = set(
    "persona rounds mapping blockedWords chatImages whisperImages chatActions chatImageLimit randomActions avoidWeather avoidPlaces".split()
)
MODEL = set("apiModel codexModel whisperApiModel whisperCodexModel chatSource whisperSource".split())
PAIR = set("id user assistant action emotion spriteArt pack picture clip".split())
LIMIT = 512 * 1024 * 1024


def obj(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()


def profile(name):
    require(isinstance(name, str) and PROFILE.fullmatch(name), "无效档案名")
    p = c.support() / "profiles" / name
    require(not p.is_symlink() and not p.parent.is_symlink())
    return p


def select(d, keys):
    return {k: v for k, v in d.items() if k in keys and v is not None}


def options(spec):
    flags = set(spec.split(","))
    require(
        flags and flags <= set("settings persona model history images memory tasks".split()),
        "请选择备份内容",
    )
    return flags


def safe_settings(cfg, roles):
    result = select(cfg, SETTINGS)
    limits = {
        "size": (64, 512),
        "volume": (0, 1),
        "minutes": (0, 10080),
        "quietStart": (0, 24),
        "quietEnd": (0, 24),
        "gravity": (0, 20000),
        "rebound": (0, 5),
        "friction": (0, 100),
        "throwForce": (0, 100),
        "artLimit": (0, 100),
        "budgetUsd": (0, 1e9),
    }
    for k, v in result.items():
        if k in limits:
            require(type(v) in (int, float) and limits[k][0] <= v <= limits[k][1])
            if k in ("minutes", "quietStart", "quietEnd", "artLimit"):
                require(type(v) == int)
        elif k in ("pack", "pendingPackRestore"):
            c.local_role(v)
        elif k=="interfaceLanguage":
            require(v in ("zh","en"))
        elif k == "placement":
            require(v in ("desktop", "codex", "hidden", "browser", "both", "off", "none"))
        elif k == "shortcut":
            require(isinstance(v, str))
        elif k == "fullResolutionByRole":
            require(isinstance(v, dict) and all(type(b) == bool for b in v.values()))
        else:
            require(type(v) == bool)
    return result


def clean_preferences(data):
    out = select(data, ROLE)
    for k, v in out.items():
        if k == "mapping":
            require(
                isinstance(v, dict)
                and all(isinstance(a, str) and isinstance(b, str) for a, b in v.items())
            )
        elif k in ("rounds", "chatImageLimit"):
            require(type(v) == int and 0 <= v <= 100)
        elif k in ("persona", "blockedWords"):
            require(isinstance(v, str) and len(v) <= 65536)
        else:
            require(isinstance(v, bool))
    return out


def portable(cfg, roles, flags):
    result = {"characterSchema": 1}
    if "settings" in flags:
        result.update(safe_settings(cfg, roles))
        if result.get("shortcut") not in ("P", "K", "J"):
            result.pop("shortcut", None)
        if "fullResolutionByRole" in result:
            result["fullResolutionByRole"] = {
                r: bool(v) for r, v in result["fullResolutionByRole"].items() if r in roles
            }
    if "memory" in flags:
        result.update(bond.shared_fields(cfg))
    if "settings" in flags and cfg.get("interfaceLanguage") in ("zh","en"):
        result["interfaceLanguage"]=cfg["interfaceLanguage"]
    if "model" in flags:
        result.update(
            {
                k: v
                for k, v in select(cfg, MODEL).items()
                if isinstance(v, str)
                and re.fullmatch(r"[\w./: -]{1,180}", v)
                and not v.lower().startswith(("sk-", "bearer ", "/"))
            }
        )
    if "persona" in flags:
        saved = cfg.get("rolePreferences") or {}
        result["rolePreferences"] = {r: clean_preferences(saved[r]) for r in roles if r in saved}
        if cfg.get("pack") in roles:
            result.update(clean_preferences(cfg))
            own = clean_preferences(cfg)
            if {"persona", "mapping", "rounds"} <= own.keys():
                result["rolePreferences"][cfg["pack"]] = own
        result["rolePreferences"] = {
            r: s
            for r, s in result["rolePreferences"].items()
            if {"persona", "rounds", "mapping"} <= s.keys()
        }
    if roles and result.get("pack") not in roles:
        result["pack"] = roles[0]
        result.update(result.get("rolePreferences", {}).get(roles[0], {}))
        result.pop("pendingPackRestore", None)
    return result


def known(folder, cfg):
    return sorted(
        {
            c.local_role(r)
            for r in [
                cfg.get("pack", "cartethyia"),
                *list((cfg.get("rolePreferences") or {}).keys()),
                *(
                    x.name
                    for x in (folder / "characters").glob("*")
                    if x.is_dir() and not x.is_symlink() and not x.name.startswith(".")
                ),
            ]
        }
    )


def safe_picture(data):
    require(0 < len(data) <= 8 * 1048576, "附件过大")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    raise ValueError("不支持的图片格式")


def export(name, role, spec, out):
    folder = profile(name)
    flags = options(spec)
    cfg = c.read(folder / "config.json")
    all_roles = known(folder, cfg)
    roles = all_roles if role == "*" else [c.local_role(role)]
    require(set(roles) <= set(all_roles), "该档案没有此角色")
    data = {
        "schema": 1,
        "profile": name,
        "roles": roles,
        "sections": sorted(flags),
        "created": int(time.time()),
        "settings": portable(cfg, roles, flags),
        "records": {},
        "tasks": [],
    }
    files = {}

    def attach(value, role, base):
        if not value or "images" not in flags:
            return None
        src = Path(value).resolve()
        allowed = [base / "images", base / "stickers", c.root(role) / "portraits"]
        if not (
            src.is_file() and any(not d.is_symlink() and src.parent == d.resolve() for d in allowed)
        ):
            return None
        require(src.stat().st_size <= 8 * 1048576)
        raw = src.read_bytes()
        key = "images/" + hashlib.sha256(raw).hexdigest() + safe_picture(raw)
        if key not in files:
            require(sum(map(len, files.values())) + len(raw) < LIMIT)
            files[key] = raw
        return key

    data["versions"] = {}
    for r in roles:
        try:
            version = c.read(c.root(r) / c.META)["version"]
            c.version(version)
            data["versions"][r] = version
        except (OSError, ValueError, TypeError, KeyError):
            pass
        base = folder / "characters" / r
        require(not base.is_symlink() and not base.parent.is_symlink())
        group = data["records"][r] = {}
        journal=folder/"companions"/(r+".json")
        if "memory" in flags and journal.is_file():
            require(not journal.is_symlink() and not journal.parent.is_symlink())
            group["bond"]=bond.clean_book(c.read(journal))
        for kind in ("history", "memory"):
            file = base / (kind + ".json")
            if kind not in flags or not file.is_file():
                continue
            require(not file.is_symlink())
            entries = group[kind] = []
            for row in c.read(file):
                entry = select(row, PAIR)
                image = attach(row.get("image"), r, base)
                if image:
                    entry["image"] = image
                art = [attach(a, r, base) for a in row.get("art", []) or []]
                if any(art):
                    entry["art"] = [a for a in art if a]
                entries.append(entry)
    db = c.support() / "reminders.sqlite3"
    if "tasks" in flags and db.is_file():
        with contextlib.closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
            data["tasks"] = [
                dict(id=i, text=t, due=d, done=bool(b))
                for i, t, d, b in conn.execute("SELECT id,body,due,done FROM reminder ORDER BY id")
            ]
    files["snapshot.json"] = obj(data)
    require(
        len(files["snapshot.json"]) <= 64 * 1048576 and sum(map(len, files.values())) <= LIMIT,
        "请分角色导出",
    )
    files["sums.json"] = obj({n: hashlib.sha256(raw).hexdigest() for n, raw in files.items()})
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        tmp = Path(td) / "backup"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for path, raw in files.items():
                z.writestr(path, raw)
        os.chmod(tmp, 0o600)
        inspect(tmp)
        os.replace(tmp, out)
    return summary(data)


def summary(data):
    return dict(
        profile=data["profile"],
        roles=data["roles"],
        versions=data.get("versions", {}),
        sections=data["sections"],
        tasks=len(data["tasks"]),
        messages=sum(len(g.get("history", [])) for g in data["records"].values()),
    )


def inspect(src):
    require(src.stat().st_size <= LIMIT + 8 * 1048576, "备份过大")
    with zipfile.ZipFile(src) as z:
        entries = z.infolist()
        require(len(entries) <= 10000 and sum(i.file_size for i in entries) <= LIMIT + 2 * 1048576)
        files = {}
        for i in entries:
            n = i.filename
            require(
                n not in files
                and not stat.S_ISLNK(i.external_attr >> 16)
                and (
                    n in ("snapshot.json", "sums.json")
                    or re.fullmatch(r"images/[a-f0-9]{64}\.(?:png|jpg|webp)", n)
                ),
                "备份中含无效路径",
            )
            require(i.file_size <= (64 if n == "snapshot.json" else 8) * 1048576)
            files[n] = z.read(i)
    sums = json.loads(files.pop("sums.json"))
    require({k: hashlib.sha256(v).hexdigest() for k, v in files.items()} == sums, "备份已损坏")
    d = json.loads(files.pop("snapshot.json"))
    require(d["schema"] == 1 and PROFILE.fullmatch(d["profile"]) and len(d["roles"]) <= 256)
    require(set(d["records"]) == set(d["roles"]) and len(d["roles"]) == len(set(d["roles"])))
    for r in d["roles"]:
        c.local_role(r)
    require(d["roles"] and isinstance(d["sections"], list))
    flags = options(",".join(d["sections"]))
    portable(d["settings"], d["roles"], flags)
    for role, v in d.get("versions", {}).items():
        require(role in d["roles"])
        c.version(v)
    for k, v in files.items():
        require(k == "images/" + sums[k] + safe_picture(v))
    for group in d["records"].values():
        for kind, rows in group.items():
            if kind=="bond":
                require("memory" in flags)
                bond.clean_book(rows)
                continue
            require(kind in ("history", "memory") and isinstance(rows, list))
            for row in rows:
                require(set(row) <= PAIR | {"art", "image"} and isinstance(row.get("art", []), list))
                require(
                    all(
                        type(v) == (bool if k == "spriteArt" else str)
                        for k, v in row.items()
                        if k != "art"
                    )
                )
                require(isinstance(row.get("user"), str) and isinstance(row.get("assistant"), str))
                for path in row.get("art", []) + ([row["image"]] if "image" in row else []):
                    require(path in files, "缺失备份附件")
    for t in d["tasks"]:
        require(
            isinstance(t.get("done"), bool)
            and str(uuid.UUID(t["id"])) == t["id"]
            and 0 < len(t["text"]) <= 256
            and isinstance(t["text"], str)
        )
        require(t["due"] is None or type(t["due"]) in (float, int) and 0 < t["due"] < 253402300800)
    return d, files


def restore(src, name, with_tasks=False):
    data, files = inspect(src)
    dest = profile(name)
    require(not dest.exists(), "档案已存在，请换一个新名称。原资料不会被覆盖。")
    root = dest.parent
    root.mkdir(parents=True, exist_ok=True)
    cfg = portable(data["settings"], data["roles"], set(data["sections"]))
    # A restored profile must never send a request before credential reconfiguration.
    cfg.update(
        chat=False,
        whispers=False,
        dreams=False,
        weatherEnabled=False,
        automaticQuota=False,
        trackCost=False,
    )
    for key in ("pack", "pendingPackRestore"):
        if key in cfg:
            c.local_role(cfg[key])
    if not (c.root(cfg.get("pack", "cartethyia")) / "pet.json").is_file():
        pending = cfg.pop("pack", "cartethyia")
        for key in ROLE:
            cfg.pop(key, None)
        cfg.update((cfg.get("rolePreferences") or {}).get("cartethyia", {}))
        cfg.update(pack="cartethyia", pendingPackRestore=pending)
    with tempfile.TemporaryDirectory(dir=root) as td:
        tmp = Path(td) / "profile"
        c.put(tmp / "config.json", cfg)
        for role, group in data["records"].items():
            base = tmp / "characters" / role
            target = dest / "characters" / role

            def store(file, kind):
                f = Path(kind) / Path(file).name
                (base / f).parent.mkdir(parents=True, exist_ok=True)
                (base / f).write_bytes(files[file])
                return str(target / f)

            for kind, rows in group.items():
                if kind=="bond":
                    c.put(tmp/"companions"/(role+".json"),bond.clean_book(rows))
                    continue
                converted = []
                for item in rows:
                    pair = select(item, PAIR)
                    if "image" in item:
                        pair["image"] = store(item["image"], "images")
                    if item.get("art"):
                        pair["art"] = [store(a, "stickers") for a in item["art"]]
                    converted.append(pair)
                c.put(base / (kind + ".json"), converted)
        added = 0
        if with_tasks and data["tasks"]:
            with reminders.db(c.support()) as db:
                for t in data["tasks"]:
                    old = t["due"] is not None and t["due"] <= time.time()
                    added += db.execute(
                        "INSERT OR IGNORE INTO reminder VALUES(?,?,?,?,?,?)",
                        (t["id"], t["text"], t["due"], None, bool(t["done"]), bool(t["done"] or old)),
                    ).rowcount
                    if old and db.execute("SELECT changes()").fetchone()[0]:
                        db.execute("INSERT OR IGNORE INTO cadence VALUES(?,?)", (t["id"], time.time()))
                tmp.rename(dest)
        else:
            tmp.rename(dest)
    return dict(restored=name, added=added)
