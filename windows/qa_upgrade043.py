"""Isolated Windows 0.4.2 / 0.4.3 lifecycle; restores the daily HKCU registration and shortcuts."""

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
parser.set_defaults(upgrade_user=False)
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
previous_setup = repo / "dist/Codex-Pet-Plus-0.4.2-Windows-x64-Setup.exe"
current_setup = repo / "dist/Codex-Pet-Plus-0.4.3-Windows-x64-Setup.exe"


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


assert digest(previous_setup) == "cb5188db736b4b78eb04e02831e3e058b2faad4203fa06c029dd25f63fc7a58a"
assert digest(current_setup) == (current_setup.with_name(current_setup.name+".sha256")).read_text().split()[0]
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
    subprocess.run(command, env=env, check=True, timeout=480)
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
    for _ in range(175):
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
    assert version()=="0.4.3" and not (fresh_data/"registration.json").exists()
    import win32gui, win32process, win32con
    def wizard_hwnd():
        handles=[]
        def match(hwnd,_):
            if win32process.GetWindowThreadProcessId(hwnd)[1]==proc.pid and "首次设置" in win32gui.GetWindowText(hwnd):
                handles.append(hwnd)
        win32gui.EnumWindows(match,None)
        return handles[0] if handles else None
    for _ in range(175):
        hwnd=wizard_hwnd()
        if hwnd:break
        time.sleep(.15)
    assert hwnd,"Installed fresh wizard did not appear"
    for _ in range(2):
        win32gui.PostMessage(hwnd,win32con.WM_KEYDOWN,win32con.VK_RETURN,0)
        win32gui.PostMessage(hwnd,win32con.WM_KEYUP,win32con.VK_RETURN,0)
        time.sleep(.5)
    until_config(fresh_data/"onboarding-v3.json",lambda c:c.get("version")=="0.4.3")
    fresh_cfg=until_config(fresh_data/"profiles/main/config.json",lambda c:c.get("chatSource")=="off" and not c["chat"])
    assert (fresh_data/"registration.json").exists() and json.loads((fresh_data/"connection.json").read_bytes())["ok"]
    subprocess.run([app/"Cartethyia.exe","--background"],env=fresh_env,check=True)
    time.sleep(1)
    assert [i.pid for i in main_instances(app)]==[proc.pid]
    result["fresh_0_4_3"]=dict(wizard=True,offline_default=True,explicit_registration=True,single_instance=True)
    installer(app / "unins000.exe", app, fresh_env, "02-fresh-uninstall")
    assert not (app / "Cartethyia.exe").exists()
    installer(previous_setup,app,env,"03-baseline")
    assert version()=="0.4.2" and gui(app)
    shutdown()
    profile=data/"profiles/main"
    profile.mkdir(parents=True,exist_ok=True)
    original=json.loads((app/"examples/config.json").read_bytes())
    old=original|dict(characterSchema=1,pack="lily",persona="蓝纸船",shortcut="J",size=173,muted=True,chatSource="api",whisperSource="inherit",apiURL="http://127.0.0.1:1/v1",apiModel="qa-paper",blockedWords="纸伞",chatImages=False,whisperImages=False,legacyHistoryRole="lily")
    old["mapping"]={**original["mapping"],"working":"clip:历史动作"}
    (profile/"config.json").write_text(json.dumps(old,ensure_ascii=False),encoding="utf8")
    (data/"onboarding-v3.json").write_text('{"version":"0.4.2"}',encoding="utf8")
    custom=codex/"pets/qa-paper"
    custom.mkdir(parents=True)
    shutil.copyfile(app/"src/pets/cartethyia/spritesheet.webp",custom/"spritesheet.webp")
    custom_sha=digest(custom/"spritesheet.webp")
    (custom/"pet.json").write_text('{"id":"qa-paper","spritesheetPath":"spritesheet.webp"}')
    assets=Path(os.environ['PET_PLUS_QA_ASSETS'])
    old_roles=Path(os.environ['PET_PLUS_QA_042'])
    for k in ('lily','phoebe'):
        old_slot=old_roles/'characters'/k/'versions/2.0.0'
        slot=data/'characters'/k
        shutil.copytree(old_slot,slot/'versions/2.0.0')
        (slot/'current.json').write_text('{"version":"2.0.0"}')
        (slot/'use-classic').touch()
    shutil.copytree(old_roles/'film-2k/lily/2.0.0',data/'film-2k/lily/2.0.0')
    (data/'characters/lily/notes.txt').write_text('user')
    roots={}
    for role,rounds in (("lily",7),("cartethyia",4)):
        place=profile/"characters"/role
        place.mkdir(parents=True,exist_ok=True)
        hist=[dict(id=f"{role}-{n}",user=f"test-{role}-{n}",assistant=f"answer-{n}") for n in range(11)]
        for kind,rows in (("history",hist),("memory",hist[-rounds:])):
            path=place/(kind+".json")
            path.write_text(json.dumps(rows),encoding="utf8")
            roots[path]=digest(path)
    sys.path.insert(0,str(repo/"src"))
    import reminders
    reminders.add(data,dict(text="折纸验收"))
    subprocess.run([app/"runtime/python.exe","-B",app/"windows/service.py","register"],env=env,check=True)
    with (codex/"config.toml").open("a",encoding="utf8") as f:
        f.write('\n[profiles.after_install]\nmodel_reasoning_effort="low"\n')
    for step,exe,ver in (("04-upgrade",current_setup,"0.4.3"),("05-repeat",current_setup,"0.4.3"),("06-rollback",previous_setup,"0.4.2"),("07-reupgrade",current_setup,"0.4.3")):
        installer(exe,app,env,step)
        proc=gui(app)
        assert version()==ver and json.loads((app/"windows-build.json").read_bytes())["version"]==ver
        conf=until_config(profile/"config.json",lambda c:c.get("pack")=="lily")
        if ver=="0.4.3":
            until_config(data/"characters/lily/current.json",lambda c:c.get("version")=="2.1.0")
            until_config(data/"characters/phoebe/current.json",lambda c:c.get("version")=="2.1.0")
            until_config(data/"film-2k/lily/2.1.0/manifest.json",lambda c:c.get("version")=="2.1.0")
            assert not (data/"characters/lily/use-classic").exists()
            assert (data/"characters/lily/notes.txt").read_text()=="user"
            assert not any((app/"src/pets/cartethyia").rglob("*.mov"))
            assert not (app/"src/pets/cartethyia/classic").exists()
            assert not (app/"src/pets/lily/pet.json").exists()
            assert (data/"characters/lily/versions/2.1.0/character.json").exists()
            until_config(profile/"status.json",lambda c:c.get("online"))
            if step=="04-upgrade":
                subprocess.run([app/"runtime/python.exe","-B","-c","import win_store as w;w.check_standard(w.c.bundled()/'cartethyia',w.catalog.bundled()['cartethyia'])"],env=env,check=True)
            conf=json.loads((profile/"config.json").read_bytes())
            for k in ("persona","blockedWords","mapping","chatImages","whisperImages"):assert conf[k]==old[k],k
            result["legacy_migration"]=dict(classic=True,existing_portable=True,external_roles=2)
        else:
            until_config(profile/"status.json",lambda c:c.get("online"))
        for k in ("size","shortcut","apiURL","apiModel","chatSource","whisperSource"):assert conf[k]==old[k],k
        assert all(digest(p)==expected for p,expected in roots.items())
        assert digest(custom/"spritesheet.webp")==custom_sha
        assert [x["text"] for x in reminders.items(data)]==["折纸验收"]
        assert len(main_instances(app))==1
        result[step]=dict(version=ver,one_instance=True,distinct_history_and_memory_preserved=True,custom_role=True,todos=True,model_and_settings=True)
    shutdown()
    # Exercise a genuinely missing role, preserving the original version tree and all user records.
    (data/"characters/lily").rename(area/"shelved-lily")
    installer(current_setup,app,env,"08-missing")
    assert gui(app)
    conf=until_config(profile/"config.json",lambda c:c.get("pendingPackRestore")=="lily" and c.get("pack")=="cartethyia")
    shutdown()
    entry=next(e for e in json.loads((repo/"characters/windows-043.json").read_bytes())["characters"] if e["id"]=="lily")
    asset=entry["components"]["standard"]
    fixture=assets/asset["file"]
    assert digest(fixture)==asset["sha256"]
    subprocess.run([app/"runtime/python.exe","-B","-c","import win_store,sys;win_store.import_file(sys.argv[1])",fixture],env=env,check=True,timeout=180)
    installer(current_setup,app,env,"08-restore-lily")
    assert gui(app)
    conf=until_config(profile/"config.json",lambda c:c.get("pack")=="lily" and not c.get("pendingPackRestore"))
    assert all(conf[k]==old[k] for k in ("persona","blockedWords","mapping","size","shortcut","apiURL","apiModel"))
    assert all(digest(p)==expected for p,expected in roots.items())
    result["restored_lily"]=dict(pack=True,persona=True,prior_mapping=True,history_and_context_digests=4)
    installer(app/"unins000.exe",app,env,"09-remove")
    restored=tomllib.loads((codex/"config.toml").read_text(encoding="utf8"))
    assert restored=={"model_reasoning_effort":"medium","profiles":{"after_install":{"model_reasoning_effort":"low"}}},restored.keys()
    assert not (app/"Cartethyia.exe").exists() and digest(custom/"spritesheet.webp")==custom_sha and all(digest(p)==expected for p,expected in roots.items())
    result["uninstall_preserved_later_config"]=True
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
if args.isolated_only:
    assert initial_instances == [(proc.pid, proc.create_time()) for proc in main_instances(userapp)]
    result.update(desktop_locked_before=before_session["locked"], desktop_locked_after=desktop_status()["locked"], daily_registration_restored=True, daily_instance_continuous=True,
                  installer_sha256=digest(current_setup))
    (out / "result.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(json.dumps(result), flush=True)
    sys.exit(0)
