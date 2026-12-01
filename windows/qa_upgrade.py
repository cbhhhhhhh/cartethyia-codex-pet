"""Use separate Codex/data/install paths for the destructive lifecycle tests. Then upgrade the real installation."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time
import tomllib
import uuid
import winreg
import psutil

parser = argparse.ArgumentParser()
parser.add_argument("directory", type=Path)
modes = parser.add_mutually_exclusive_group(required=True)
modes.add_argument("--upgrade-user", action="store_true")
modes.add_argument("--isolated-only", action="store_true", help="Preserve the daily installation and its running PID")
args = parser.parse_args()
out = args.directory.resolve()
out.mkdir(parents=True, exist_ok=True)
repo = Path(__file__).resolve().parents[1]
real_env = dict(os.environ)
local = Path(real_env["LOCALAPPDATA"])
userapp = local / "Programs/CartethyiaPet"
userdata = local / "CartethyiaPet"
home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
previous_setup = repo / "dist/Cartethyia-0.2.1-Windows-x64-Setup.exe"
current_setup = repo / "dist/Cartethyia-0.2.2-Windows-x64-Setup.exe"


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


assert digest(previous_setup) == "0c45249e233c0cae6ffad7bb2eea47c0f46c117fe35b8aa6924507aad01e2db4"
assert digest(current_setup) == (current_setup.parent / "SHA256SUMS-Windows.txt").read_text().split()[0]
backup = userdata / "backup" / ("before-0.2.2-" + uuid.uuid4().hex)
if args.upgrade_user:
    backup.mkdir(parents=True)
    if (userdata / "profiles").is_dir():
        shutil.copytree(
            userdata / "profiles",
            backup / "profiles",
            ignore=shutil.ignore_patterns("status.json", "*.lock"),
        )
    if (home / "config.toml").exists():
        shutil.copy2(home / "config.toml", backup / "codex.toml")


def todos(path):
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
        return (
            list(db.execute("select * from todos"))
            if db.execute("select 1 from sqlite_master where name='todos'").fetchone()
            else list(db.iterdump())
        )


dbpath = userdata / "reminders.sqlite3"
if args.upgrade_user and dbpath.exists():
    with (
        sqlite3.connect(dbpath.as_uri() + "?mode=ro", uri=True) as src,
        sqlite3.connect(backup / "reminders.sqlite3") as dest,
    ):
        src.backup(dest)
area = out / ("isolated-" + uuid.uuid4().hex[:8])
app = area / "app"
qa_local = area / "Local"
data = qa_local / "CartethyiaPet"
codex = area / "Codex"
codex.mkdir(parents=True)
env = dict(real_env, LOCALAPPDATA=str(qa_local), CODEX_HOME=str(codex))
(codex / "config.toml").write_text('model_reasoning_effort="medium"\n', encoding="utf8")
reg = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{4B5A08E3-1FB6-40AC-B847-3F96BDBA4CF2}_is1"


def version():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg) as key:
        return winreg.QueryValueEx(key, "DisplayVersion")[0]


def installer(exe, path, env, step):
    args = [exe, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/LOG=" + str(out / (step + ".log"))]
    if exe in (previous_setup, current_setup):
        args += [
            "/DIR=" + str(path),
            "/GROUP=" + ("卡提希娅" if path == userapp else "Cartethyia QA " + area.name),
        ]
    subprocess.run(args, env=env, check=True, timeout=180)
    time.sleep(0.8)


def main_instances(binary):
    result = []
    for p in psutil.process_iter(["name", "exe"]):
        if p.info["name"] != "pythonw.exe" or not p.info["exe"]:
            continue
        if Path(p.info["exe"]) != binary / "runtime/pythonw.exe":
            continue
        try:
            args = p.cmdline()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        if not any(Path(a).name.lower() == "app.py" for a in args):
            continue
        if "--profile" not in args or args[args.index("--profile") + 1] == "main":
            result.append(p)
    return result


def gui(binary):
    for _ in range(50):
        instances = main_instances(binary)
        if len(instances) == 1:
            return instances[0]
        time.sleep(0.2)
    raise RuntimeError("Expected one installed main GUI")


def until_config(path, predicate):
    for _ in range(60):
        try:
            cfg = json.loads(path.read_bytes())
            if predicate(cfg):
                return cfg
        except (FileNotFoundError, ValueError):
            pass
        time.sleep(.15)
    raise RuntimeError("Timed out waiting for the installed GUI to persist settings")


def shutdown():
    subprocess.run(
        [app / "runtime/python.exe", "-B", app / "windows/service.py", "shutdown"], check=True, env=env
    )
    time.sleep(1)


def registration():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg) as key:
        return {name: (value, kind) for name, value, kind in
                (winreg.EnumValue(key, i) for i in range(winreg.QueryInfoKey(key)[1]))}


if args.isolated_only:
    from qa_session import desktop_status
    before_session = desktop_status()
    assert not before_session["locked"] and before_session["foreground_available"]
    registry_backup = out / "daily-uninstall-registration.reg"
    subprocess.run(["reg.exe", "export", "HKCU\\" + reg, str(registry_backup), "/y"], check=True,
                   stdout=subprocess.DEVNULL)
    original_registry = registration()
    initial_instances = [(proc.pid, proc.create_time()) for proc in main_instances(userapp)]

result = {}
try:
    installer(current_setup, app, env, "01-fresh")
    assert (
        version() == "0.2.2" and gui(app) and json.loads((data / "connection.json").read_bytes())["ok"]
    )
    result["fresh_0_2_2"] = True
    installer(app / "unins000.exe", app, env, "02-fresh-uninstall")
    assert not (app / "Cartethyia.exe").exists()
    installer(previous_setup, app, env, "03-baseline")
    assert version() == "0.2.1" and gui(app)
    shutdown()
    profile = data / "profiles/main"
    cfg = {
        "pack": "cartethyia",
        "persona": "纸船测试员",
        "model": "qa-saved.gguf",
        "shortcut": "J",
        "size": 173,
        "muted": True,
    }
    before = json.loads((profile / "config.json").read_bytes())
    custom=codex/"pets/qa-paper"
    custom.mkdir(parents=True)
    shutil.copy2(app/"art/pets/cartethyia/spritesheet.webp",custom/"spritesheet.webp")
    (custom/"pet.json").write_text('{"id":"qa-paper","spritesheetPath":"spritesheet.webp"}')
    custom_sha=digest(custom/"spritesheet.webp")
    cfg.update(pack="qa-paper",persona="纸船测试员\n请记住多行。",apiURL="http://127.0.0.1:1/v1",apiModel="qa-fixture")
    cfg_fixture = dict(replyArt=False,blockedWords="纸伞")
    for key in ("chatImages","whisperImages"):
        before.pop(key,None)
    (profile / "config.json").write_text(json.dumps({**before, **cfg, **cfg_fixture}), encoding="utf8")
    saved = [dict(id="synthetic", user="纸船", assistant="收到了。")]
    for n in ("history", "memory"):
        (profile / (n + ".json")).write_text(json.dumps(saved, ensure_ascii=False), encoding="utf8")
    sys.path.insert(0, str(repo / "src"))
    import reminders

    reminders.add(data, dict(text="折纸验收"))
    with (codex / "config.toml").open("a", encoding="utf8") as f:
        f.write('\n[profiles.after_install]\nmodel_reasoning_effort="low"\n')
    for exe, ver, step in (
        (current_setup, "0.2.2", "04-upgrade"),
        (previous_setup, "0.2.1", "05-rollback"),
        (current_setup, "0.2.2", "06-upgrade"),
    ):
        installer(exe, app, env, step)
        assert gui(app) and version() == ver
        conf = until_config(profile / "config.json", lambda c: ver != "0.2.2" or c.get("chatImages") is False)
        if ver == "0.2.2":
            assert conf["blockedWords"]=="纸伞" and conf["chatImages"] is False and conf["whisperImages"] is False
        assert digest(custom/"spritesheet.webp")==custom_sha
        assert all(conf[k] == v for k, v in cfg.items())
        assert all(
            json.loads((profile / (n + ".json")).read_bytes()) == saved for n in ("history", "memory")
        )
        assert [x["text"] for x in reminders.items(data)] == ["折纸验收"]
        result[step] = dict(version=ver, settings=True, history=True, memory=True, todos=True,custom_pack=True,api_model=True)
    installer(app / "unins000.exe", app, env, "07-remove")
    restored = tomllib.loads((codex / "config.toml").read_text(encoding="utf8"))
    assert restored == {
        "model_reasoning_effort": "medium",
        "profiles": {"after_install": {"model_reasoning_effort": "low"}},
    }
    assert not (app / "Cartethyia.exe").exists()
    result["uninstall_preserved_later_config"] = True
finally:
    if args.isolated_only:
        subprocess.run(["reg.exe", "import", str(registry_backup)], check=True, stdout=subprocess.DEVNULL)
        assert original_registry == registration()
    else:
        installer(current_setup, userapp, real_env, "08-real-upgrade")
if args.isolated_only:
    assert initial_instances == [(proc.pid, proc.create_time()) for proc in main_instances(userapp)]
    assert not desktop_status()["locked"]
    result.update(unlocked_before_and_after=True, daily_registration_restored=True, daily_instance_continuous=True,
                  installer_sha256=digest(current_setup))
    (out / "result.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(json.dumps(result), flush=True)
    sys.exit(0)
gui(userapp)
installer(current_setup, userapp, real_env, "09-repeat-user-install")
p = gui(userapp)
time.sleep(1)
assert [item.pid for item in main_instances(userapp)] == [p.pid]
result["repeated_real_install_main_instances"] = 1
sys.path.insert(0, str(userapp / "src"))
from dialogue import migrate_words
assert version() == "0.2.2" and json.loads((userdata / "connection.json").read_bytes())["ok"]
for f in (backup / "profiles").rglob("*"):
    if not f.is_file():
        continue
    dest = userdata / "profiles" / f.relative_to(backup / "profiles")
    if f.name == "config.json":
        old = json.loads(f.read_bytes())
        expected = migrate_words(dict(old)) if f.parent.name == "main" else old
        new = until_config(dest, lambda c: c.get("blockedWords") == expected.get("blockedWords"))
        assert all(new.get(k) == v for k, v in expected.items() if k not in ("x", "y"))
        if f.parent.name == "main":
            result["user_word_migration"] = all(k not in new for k in ("avoidWeather", "avoidPlaces"))
            assert result["user_word_migration"]
    elif f.name != "usage.json":
        assert digest(f) == digest(dest)
if (backup / "reminders.sqlite3").exists():
    assert todos(backup / "reminders.sqlite3") == todos(dbpath)
owned = tomllib.loads((home / "config.toml").read_text(encoding="utf-8-sig"))
if (backup / "codex.toml").exists():
    assert owned == tomllib.loads((backup / "codex.toml").read_text(encoding="utf-8-sig"))
from_connection = json.loads((userdata / "connection.json").read_bytes())
manifest_path = next(path for path in userdata.glob("**/plugins/pet-plus/.codex-plugin/plugin.json")
                     if "backup" not in path.relative_to(userdata).parts)
plugin = json.loads(manifest_path.read_bytes())
assert plugin["name"] == "pet-plus" and plugin["version"] == "0.2.2-win.1"
assert from_connection["ok"] and len(plugin["hooks"]["hooks"]) == 7
result["plugin"] = dict(version=plugin["version"], hooks=sorted(plugin["hooks"]["hooks"]))
stage = repo / ".build/windows-app-0.2.2"
files = [f for f in stage.rglob("*") if f.is_file() and "__pycache__" not in f.parts]
assert all(digest(f) == digest(userapp / f.relative_to(stage)) for f in files)
result.update(
    user_version=version(),
    retained_user_data=True,
    installed_files_verified=len(files),
    gui_pid=p.pid,
    installer_sha256=digest(current_setup),
)
(out / "result.json").write_text(json.dumps(result, indent=2), encoding="utf8")
print(json.dumps(result), flush=True)
