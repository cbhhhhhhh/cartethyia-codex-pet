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
previous_setup = repo / "dist/Cartethyia-0.2.2-Windows-x64-Setup.exe"
current_setup = repo / "dist/Codex-Pet-Plus-0.3.0-Windows-x64-Setup.exe"


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


assert digest(previous_setup) == "4ef80daea1e1c8a4a4212415df5439f30216f2d966c2c384b8ac2197fd87b9be"
assert digest(current_setup) == (current_setup.parent / "SHA256SUMS-Windows.txt").read_text().split()[0]
backup = userdata / "backup" / ("before-0.3.0-" + uuid.uuid4().hex)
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


test_group = "Cartethyia QA " + area.name


def installer(exe, path, env, step):
    command = [exe, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/LOG=" + str(out / (step + ".log"))]
    if exe in (previous_setup, current_setup):
        if path != userapp and args.isolated_only:
            # Silent Inno installs can prefer the registered group even when /GROUP is set.
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, reg, access=winreg.KEY_SET_VALUE) as prior:
                winreg.SetValueEx(prior, "Inno Setup: Icon Group", 0, winreg.REG_SZ, test_group)
        command += [
            "/DIR=" + str(path),
            "/GROUP=" + ("卡提希娅" if path == userapp else test_group),
        ]
    subprocess.run(command, env=env, check=True, timeout=180)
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
        time.sleep(.35)
    raise RuntimeError("Timed out waiting for the installed GUI to persist "+path.name)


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
    # Installer lifecycle is independent of the separate physical input and DPI pass.
    registry_backup = out / "daily-uninstall-registration.reg"
    subprocess.run(["reg.exe", "export", "HKCU\\" + reg, str(registry_backup), "/y"], check=True,
                   stdout=subprocess.DEVNULL)
    original_registry = registration()
    from win32com.client import Dispatch
    from win32com.shell import shell, shellcon
    programs = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_PROGRAMS, 0, 0)).resolve()
    registered_group = original_registry["Inno Setup: Icon Group"][0]
    daily_groups = {registered_group, "Codex Pet Plus", "卡提希娅"}
    assert all(Path(group).name == group and group not in (".", "..") for group in daily_groups)
    daily_links = [programs / group / name for group in sorted(daily_groups)
                   for name in ("Codex Pet Plus.lnk", "卡提希娅.lnk", "安装与使用说明.lnk", "卸载卡提希娅.lnk")]
    link_backup = area / "daily-start-menu"
    for link in daily_links:
        if link.is_file():
            copy = link_backup / link.relative_to(programs)
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(link, copy)
    initial_instances = [(proc.pid, proc.create_time()) for proc in main_instances(userapp)]

result = {}
try:
    fresh_local=area/"FreshLocal"
    fresh_home=area/"FreshCodex"
    fresh_home.mkdir()
    fresh_env=dict(env,LOCALAPPDATA=str(fresh_local),CODEX_HOME=str(fresh_home))
    fresh_data=fresh_local/"CartethyiaPet"
    installer(current_setup, app, fresh_env, "01-fresh")
    proc=gui(app)
    assert version()=="0.3.0" and not (fresh_data/"registration.json").exists()
    import win32gui, win32process, win32con
    def wizard_hwnd():
        handles=[]
        def match(hwnd,_):
            if win32process.GetWindowThreadProcessId(hwnd)[1]==proc.pid and "首次设置" in win32gui.GetWindowText(hwnd):
                handles.append(hwnd)
        win32gui.EnumWindows(match,None)
        return handles[0] if handles else None
    for _ in range(60):
        hwnd=wizard_hwnd()
        if hwnd:break
        time.sleep(.15)
    assert hwnd,"Installed fresh wizard did not appear"
    for _ in range(2):
        win32gui.PostMessage(hwnd,win32con.WM_KEYDOWN,win32con.VK_RETURN,0)
        win32gui.PostMessage(hwnd,win32con.WM_KEYUP,win32con.VK_RETURN,0)
        time.sleep(.5)
    until_config(fresh_data/"onboarding-v3.json",lambda c:c.get("version")=="0.3.0")
    fresh_cfg=until_config(fresh_data/"profiles/main/config.json",lambda c:c.get("chatSource")=="off" and not c["chat"])
    assert (fresh_data/"registration.json").exists() and json.loads((fresh_data/"connection.json").read_bytes())["ok"]
    subprocess.run([app/"Cartethyia.exe","--background"],env=fresh_env,check=True)
    time.sleep(1)
    assert [i.pid for i in main_instances(app)]==[proc.pid]
    result["fresh_0_3_0"]=dict(wizard=True,offline_default=True,explicit_registration=True,single_instance=True)
    installer(app / "unins000.exe", app, fresh_env, "02-fresh-uninstall")
    assert not (app / "Cartethyia.exe").exists()
    installer(previous_setup, app, env, "03-baseline")
    assert version() == "0.2.2" and gui(app)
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
    cfg_fixture = dict(replyArt=False,blockedWords="纸伞",chatSource="local",whisperSource="local")
    for key in ("chatImages","whisperImages"):
        before.pop(key,None)
    (profile / "config.json").write_text(json.dumps({**before, **cfg, **cfg_fixture}), encoding="utf8")
    saved = [dict(id="synthetic", user="纸船", assistant="收到了。")]
    images=profile/"images"
    images.mkdir(exist_ok=True)
    attachment=images/"paper.png"
    shutil.copyfile(app/"src/web/portraits/calm-0.png",attachment)
    saved[0]["image"]=str(attachment)
    for n in ("history", "memory"):
        (profile / (n + ".json")).write_text(json.dumps(saved, ensure_ascii=False), encoding="utf8")
    sys.path.insert(0, str(repo / "src"))
    import reminders

    reminders.add(data, dict(text="折纸验收"))
    with (codex / "config.toml").open("a", encoding="utf8") as f:
        f.write('\n[profiles.after_install]\nmodel_reasoning_effort="low"\n')
    for exe, ver, step in (
        (current_setup, "0.3.0", "04-upgrade"),
        (previous_setup, "0.2.2", "05-rollback"),
        (current_setup, "0.3.0", "06-upgrade"),
    ):
        installer(exe, app, env, step)
        assert gui(app) and version() == ver
        conf = until_config(profile / "config.json", lambda c: ver != "0.3.0" or c.get("chatImages") is False)
        if ver == "0.3.0":
            migrated=profile/"characters/qa-paper"
            assert conf["pendingProviderChoice"] and conf["chatSource"]=="off" and conf["whisperSource"]=="off"
            for filename in ("history.json","memory.json"):
                row=json.loads((migrated/filename).read_bytes())[0]
                assert row["user"]==saved[0]["user"] and row["assistant"]==saved[0]["assistant"]
                assert Path(row["image"])==migrated/"images/paper.png" and digest(Path(row["image"]))==digest(attachment)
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
        link_shell = Dispatch("WScript.Shell")
        restored_links = 0
        for link in daily_links:
            copy = link_backup / link.relative_to(programs)
            if copy.is_file() and (not link.is_file() or link.read_bytes() != copy.read_bytes()):
                if link.is_file():
                    fixture_target = Path(link_shell.CreateShortcut(str(link)).TargetPath).resolve()
                    assert fixture_target.is_relative_to(app.resolve()), "Shortcut changed outside this fixture"
                link.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(copy, link)
                restored_links += 1
            elif link.is_file() and not copy.is_file():
                target = Path(link_shell.CreateShortcut(str(link)).TargetPath).resolve()
                if target.is_relative_to(app.resolve()):
                    link.unlink()
                    restored_links += 1
        assert all(not (link_backup / link.relative_to(programs)).is_file() or
                   link.read_bytes() == (link_backup / link.relative_to(programs)).read_bytes() for link in daily_links)
        result.update(daily_start_links_preserved=True, shortcut_repairs_after_fixture=restored_links)
    else:
        installer(current_setup, userapp, real_env, "08-real-upgrade")
if args.isolated_only:
    assert initial_instances == [(proc.pid, proc.create_time()) for proc in main_instances(userapp)]
    result.update(desktop_locked_before=before_session["locked"], desktop_locked_after=desktop_status()["locked"], daily_registration_restored=True, daily_instance_continuous=True,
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
assert version() == "0.3.0" and json.loads((userdata / "connection.json").read_bytes())["ok"]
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
assert plugin["name"] == "pet-plus" and plugin["version"] == "0.3.0-win.1"
assert from_connection["ok"] and len(plugin["hooks"]["hooks"]) == 7
result["plugin"] = dict(version=plugin["version"], hooks=sorted(plugin["hooks"]["hooks"]))
stage = repo / ".build/windows-app-0.3.0"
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
