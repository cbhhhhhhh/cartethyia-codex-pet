"""Drive a disposable installation profile during a soak. Run with a development Python on Windows."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import time

import psutil

SCRIPTS = Path(__file__).resolve().parent
PROFILE = "hour"
PROMPT = "你好，请只用一句话问候纸船。"
parser = argparse.ArgumentParser()
parser.add_argument("install", type=Path)
parser.add_argument("area", type=Path, help="New directory reserved for this synthetic profile")
parser.add_argument("operation", choices=["start", "chat", "action", "toggle", "work", "stop"])
args = parser.parse_args()
install, area = args.install.resolve(), args.area.resolve()
local, home = area / "local", area / "codex"
profile = local / "CartethyiaPet" / "profiles" / PROFILE
env = dict(os.environ, LOCALAPPDATA=str(local), CODEX_HOME=str(home), CARTETHYIA_QA_LOG=str(area / "audit.jsonl"))


def read(path):
    return json.loads(path.read_bytes())


def wait(predicate, seconds=7):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        time.sleep(.05)
    raise TimeoutError("Timed out waiting for the isolated pet")


def launcher(*arguments):
    subprocess.run([install / "Cartethyia.exe", "--profile", PROFILE, *arguments], env=env, check=True)


def start():
    area.mkdir(parents=True, exist_ok=True)
    if any(area.iterdir()):
        raise ValueError("Choose an empty directory for the disposable installation profile")
    (home / "sessions").mkdir(parents=True)
    (home / "config.toml").write_text("project_doc_max_bytes=0\n[features]\nplugins=false\napps=false\n", encoding="utf8")
    profile.mkdir(parents=True)
    user = ctypes.windll.user32
    shortcut = next((key for key in "UYJKV3456789" if user.RegisterHotKey(None, 1, 3 | 0x4000, ord(key))), None)
    if not shortcut:
        raise RuntimeError("No free Ctrl+Alt shortcut for the temporary profile")
    user.UnregisterHotKey(None, 1)
    config = dict(persona="你是纸船测试伙伴，请简短回答。", chatSource="local", blockedWords="",
                  x=350, y=260, size=144, placement="desktop", hideFullscreen=True, shortcut=shortcut,
                  voiceChat=False, roaming=False, asleep=False, randomActions=True, notifications=True, whispers=False)
    (profile / "config.json").write_text(json.dumps(config, ensure_ascii=False), encoding="utf8")
    runtime = Path(os.environ["LOCALAPPDATA"]) / "CartethyiaPet" / "runtime"
    for source in runtime.rglob("*"):
        if source.is_file() and source.suffix.lower() in (".gguf", ".exe", ".dll"):
            target = local / "CartethyiaPet" / "runtime" / source.relative_to(runtime)
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(source, target)
    launcher("--background")
    lock = local / "CartethyiaPet" / "instance-hour.lock"
    wait(lambda: (profile / "status.json").exists() and lock.exists())
    pid = int(lock.read_bytes().splitlines()[0])
    (area / "pid").write_text(str(pid))
    return pid


def same_process(pid):
    proc = psutil.Process(pid)
    assert Path(proc.exe()) == install / "runtime/pythonw.exe"
    assert PROFILE in proc.cmdline()
    assert Path(proc.environ()["LOCALAPPDATA"]).resolve() == local
    return proc


def exercise_ui(pid, operation):
    import win32api
    import win32gui as gui
    import win32process
    from pywinauto import Desktop

    ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))

    def windows():
        handles = []
        def collect(hwnd, _):
            if win32process.GetWindowThreadProcessId(hwnd)[1] == pid:
                handles.append(hwnd)
        gui.EnumWindows(collect, None)
        return handles

    def by_title(title):
        return next((h for h in windows() if gui.GetWindowText(h) == title and "QWindowTool" in gui.GetClassName(h)), None)

    def popups():
        return [h for h in windows() if gui.IsWindowVisible(h) and "QWindowPopup" in gui.GetClassName(h)]

    def uia(hwnd):
        return Desktop(backend="uia").window(handle=hwnd).wrapper_object()

    def click(hwnd, sequence):
        left, top, right, bottom = gui.GetClientRect(hwnd)
        pt = win32api.MAKELONG((right-left)//2, (bottom-top)//2)
        for msg, key in sequence:
            gui.PostMessage(hwnd, msg, key, pt)

    for popup in popups():
        gui.PostMessage(popup, 0x100, 27, 0)
        gui.PostMessage(popup, 0x101, 27, 0)
    time.sleep(.15)
    pet = wait(lambda: by_title("Cartethyia"))
    key = read(profile / "config.json")["shortcut"]
    def shortcut():
        gui.PostMessage(pet, 0x312, 1, (ord(key) << 16) | 3)
    if not gui.IsWindowVisible(pet):
        shortcut()
        wait(lambda: gui.IsWindowVisible(pet))
    if operation == "toggle":
        shortcut()
        wait(lambda: not gui.IsWindowVisible(pet) and read(profile / "config.json")["placement"] == "off")
        shortcut()
        wait(lambda: gui.IsWindowVisible(pet) and read(profile / "config.json")["placement"] == "desktop")
        return dict(delivery="WM_HOTKEY", restored=True)
    if operation == "chat":
        path = profile / "history.json"
        count = len(read(path)) if path.exists() else 0
        click(pet, [(0x201, 1), (0x202, 0)])
        card = uia(wait(lambda: by_title("Cartethyia · 气泡")))
        edit = wait(lambda: next((x for x in card.descendants(control_type="Edit") if x.is_visible()), None))
        edit.set_edit_text(PROMPT)
        next(x for x in card.descendants(control_type="Button") if x.window_text() == "发送").invoke()
        wait(lambda: path.exists() and len(read(path)) > count, 110)
        item = read(path)[-1]
        assert item["user"] == PROMPT and item["assistant"]
        return dict(text_characters=len(item["assistant"]))
    click(pet, [(0x204, 2), (0x205, 0)])
    def menu_item(names):
        for h in popups():
            for item in uia(h).descendants(control_type="MenuItem"):
                if item.window_text() in names:
                    return item
        return None
    wait(lambda: menu_item({"点播动作"})).expand()
    wait(lambda: menu_item({"礼仪", "生活"})).expand()
    choices = read(install / "art/pets/cartethyia/pet-plus.json")["clips"]
    item = wait(lambda: menu_item(choices))
    title = item.window_text()
    item.invoke()
    interaction = profile / "interaction.json"
    wait(lambda: interaction.exists() and read(interaction).get("clip") == title)
    return dict(clip=title)


def work():
    from datetime import datetime
    sys.path[:0] = [str(SCRIPTS), str(install / "src")]
    from qa_loopback import tool_provider
    from qa_account import initialize
    from preference import Rpc

    os.environ.update(CODEX_HOME=str(home), LOCALAPPDATA=str(local))
    empty = area / "empty"
    empty.mkdir(exist_ok=True)
    name = "qa_check_hour_window"
    with tool_provider([name]) as options:
        rpc = Rpc(options, cwd=empty, internal=False)
        try:
            initialize(rpc)
            tool = dict(type="function", name=name, description="Synthetic window test",
                        inputSchema=dict(type="object", properties={}), deferLoading=False)
            tid = rpc.call("thread/start", dict(cwd=str(empty), sandbox="read-only",
                           approvalPolicy="never", dynamicTools=[tool]))["thread"]["id"]
            turn = rpc.call("turn/start", dict(threadId=tid, input=[dict(type="text", text="Test a local window.")]))["turn"]["id"]
            deadline = time.monotonic() + 40
            while time.monotonic() < deadline:
                try:
                    msg = rpc.next_event(.1)
                except queue.Empty:
                    continue
                if not msg:
                    continue
                if msg.get("method") == "item/tool/call":
                    time.sleep(1.4)
                    rpc.send(dict(id=msg["id"], result=dict(success=True, contentItems=[dict(type="inputText", text="OK")])))
                if msg.get("method") == "turn/completed" and msg["params"]["turn"]["id"] == turn:
                    break
            else:
                raise TimeoutError("Official local Codex turn did not complete")
        finally:
            rpc.close()
    path = next((home / "sessions").rglob("*" + tid + ".jsonl"))
    stamps = {}
    for line in path.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        kind = row.get("payload", {}).get("type")
        if kind in ("task_started", "task_complete"):
            stamps[kind] = datetime.fromisoformat(row["timestamp"]).timestamp()
    time.sleep(1.2)
    audit = [json.loads(line) for line in (area / "audit.jsonl").read_text().splitlines()]
    visible = next(r for r in audit if r.get("thread") == tid and r.get("painted") in ("thinking", "working"))
    idle = next(r for r in audit if r["at"] >= visible["at"] and r.get("painted") == "idle")
    notices = [r for r in audit if r.get("turn") == turn and r.get("notice") == "success"]
    start_ms = round((visible["at"] - stamps["task_started"]) * 1000)
    idle_ms = round((idle["at"] - stamps["task_complete"]) * 1000)
    assert len(notices) == 1 and 0 <= start_ms < 1000 and 0 <= idle_ms < 1000
    return dict(start_ms=start_ms, end_to_idle_ms=idle_ms, notices=len(notices), model_provider="local Responses")


if args.operation == "start":
    pid = start()
    same_process(pid)
    result = dict(started=True)
else:
    pid = int((area / "pid").read_text())
    process = same_process(pid)
    if args.operation == "stop":
        subprocess.run([install / "runtime/python.exe", "-X", "utf8", "-B",
                        install / "windows/service.py", "shutdown"], env=env, check=True)
        process.wait(10)
        result = dict(stopped=True)
    else:
        result = work() if args.operation == "work" else exercise_ui(pid, args.operation)
print(json.dumps(dict(pid=pid, operation=args.operation, **result), ensure_ascii=False))
