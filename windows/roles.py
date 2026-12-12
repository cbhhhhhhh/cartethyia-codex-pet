"""Character selection and profile migration shared by settings, library and onboarding."""
from copy import deepcopy
from pathlib import Path
import shutil

from common import CODEX, ROOT, read, write
import characters
from dialogue import migrate_words

ROLE_KEYS = ("persona", "rounds", "mapping", "blockedWords", "chatImages", "whisperImages",
             "chatActions", "chatImageLimit", "randomActions")


def info(role):
    folder = characters.root(role)
    if (folder / characters.META).is_file():
        return characters.metadata(folder)
    pet = read(folder / "pet.json", {})
    name = pet.get("displayName") or role
    return dict(id=role, name=name, nameEN=name, shortName=name, version="", cover="",
                description="Codex 自定义宠物", persona=f"你是{name}。以第一人称自然地说简短中文。")


def available():
    ids = []
    for parent in (characters.bundled(), characters.support() / "characters", CODEX / "pets"):
        if not parent.exists():
            continue
        for path in sorted(parent.iterdir()):
            try:
                role = characters.local_role(path.name)
                if role not in ids and (characters.root(role) / "pet.json").is_file():
                    ids.append(role)
            except ValueError:
                continue
    return ids


def catalog():
    import win_catalog
    return win_catalog.bundled()


def defaults():
    return read(ROOT / "examples/config.json", {})


def load_profile(path):
    base = defaults()
    saved = read(path, {})
    cfg = migrate_words(dict(saved)) if saved else {}
    snapshot=path.with_name("config.before-0.4.3.json")
    if path.exists() and not snapshot.exists():
        shutil.copy2(path,snapshot)
    if path.exists() and not cfg.get("characterSchema"):
        backup = path.with_name("config.before-0.3.0.json")
        if not backup.exists():
            shutil.copy2(path, backup)
    if "replyArt" in cfg:
        for key in ("chatImages", "whisperImages"):
            cfg.setdefault(key, cfg["replyArt"])
    if saved and not cfg.get("characterSchema") and saved.get("chatSource") not in ("api", "codex", "off"):
        cfg["pendingProviderChoice"] = True
    if cfg.get("chatSource") not in ("api", "codex"):
        cfg.update(chatSource="off", chat=False)
        if cfg.get("whisperSource") not in ("api", "codex"):
            cfg.update(whispers=False, dreams=False)
    if cfg.get("whisperSource") == "local":
        cfg.update(whisperSource="off", whispers=False, dreams=False)
    if saved.get("asleep") and "lastPlacement" not in saved:
        cfg.update(lastPlacement=saved.get("placement", "desktop"), placement="off", asleep=False)
    values = {**base, **cfg, "characterSchema": 1}
    values["mapping"] = {**base["mapping"], **(cfg.get("mapping") or {})}
    values.setdefault("lastPlacement", values["placement"] if values["placement"] != "off" else "desktop")
    values.setdefault("legacyHistoryRole", values["pack"])
    installed=available()
    pending=values.get("pendingPackRestore")
    if pending in installed:
        select(values,pending)
        values.pop("pendingPackRestore",None)
    elif values["pack"] not in installed and "cartethyia" in installed:
        previous=values["pack"]
        select(values,"cartethyia")
        if previous in catalog():values["pendingPackRestore"]=previous
    values.setdefault("fullResolutionByRole", {values["pack"]:bool(values.get("fullResolution"))})
    values["fullResolution"]=values["fullResolutionByRole"].get(values["pack"],False)
    if saved and values != saved:
        write(path, values)
    return values


def select(cfg, role):
    if role == cfg["pack"]:
        return
    if role not in available():
        raise ValueError("找不到选中的角色")
    saved = cfg.setdefault("rolePreferences", {})
    saved[cfg["pack"]] = {k: deepcopy(cfg.get(k)) for k in ROLE_KEYS if k in cfg}
    cfg.pop("pendingPackRestore",None)
    fresh = defaults()
    fresh["persona"] = info(role)["persona"]
    cfg.update({k: deepcopy(saved.get(role, {}).get(k, fresh[k])) for k in ROLE_KEYS})
    cfg["pack"] = role
    cfg["fullResolution"] = cfg.get("fullResolutionByRole",{}).get(role,False)
