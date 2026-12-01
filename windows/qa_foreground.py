"""Use the real foreground Codex window and a separate native fullscreen window on an unlocked desktop."""
import argparse
import ctypes as C
from ctypes import wintypes as W
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path)
parser.add_argument("--status", action="store_true")
parser.add_argument("--observe-pid",type=int,help="Also verify visibility of this already-running installed pet")
parser.add_argument("--bounds-only", action="store_true", help="Check real external window bounds without changing foreground")
parser.add_argument("--companion-window", type=Path)
args = parser.parse_args()
user = C.WinDLL("user32", use_last_error=True)
kernel = C.WinDLL("kernel32", use_last_error=True)


sys.path.append(str(Path(__file__).resolve().parent))
from qa_session import bind, desktop_status


front = bind(user, "GetForegroundWindow", W.HWND)
class_name = bind(user, "GetClassNameW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
owner_pid = bind(user, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))
activate = bind(user, "SetForegroundWindow", W.BOOL, W.HWND)
show = bind(user, "ShowWindow", W.BOOL, W.HWND, C.c_int)
iconic = bind(user, "IsIconic", W.BOOL, W.HWND)
visible = bind(user, "IsWindowVisible", W.BOOL, W.HWND)
key_event = bind(user, "keybd_event", None, W.BYTE, W.BYTE, W.DWORD, C.c_size_t)
process_open = bind(kernel, "OpenProcess", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
process_path = bind(kernel, "QueryFullProcessImageNameW", W.BOOL, W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD))
close_handle = bind(kernel, "CloseHandle", W.BOOL, W.HANDLE)


def codex_windows():
    found = []
    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def inspect(hwnd, unused):
        name = C.create_unicode_buffer(256)
        class_name(hwnd, name, len(name))
        if not name.value.startswith("Chrome_WidgetWin") or not visible(hwnd):
            return True
        pid = W.DWORD()
        owner_pid(hwnd, C.byref(pid))
        handle = process_open(0x1000, False, pid)
        if handle:
            try:
                location, length = C.create_unicode_buffer(32768), W.DWORD(32768)
                if process_path(handle, 0, location, C.byref(length)):
                    path = Path(location.value.lower())
                    if path.name == "codex.exe" or path.name == "chatgpt.exe" and "openai.codex_" in str(path):
                        found.append(int(hwnd))
            finally:
                close_handle(handle)
        return True
    user.EnumWindows(inspect, 0)
    return found


if args.status:
    print(json.dumps({**desktop_status(), "codex_windows":len(codex_windows())}))
    sys.exit(0)

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QCursor, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QWidget

app = QApplication([])
app.setQuitOnLastWindowClosed(False)
if args.companion_window:
    area = args.companion_window
    window = QWidget()
    window.setWindowTitle("Cartethyia QA fullscreen check")
    window.resize(520, 340)
    window.show()
    last = [""]
    def poll():
        try:
            command = (area / "requested").read_text(encoding="ascii")
        except (OSError, UnicodeError):
            return
        if not command or command == last[0]:
            return
        last[0] = command
        if command == "quit":
            app.quit()
            return
        if command == "fullscreen":
            window.showFullScreen()
        elif command=="maximized":
            window.showMaximized()
        elif command == "normal":
            window.showNormal()
        else:
            return
        (area / "response").write_text(command + "/" + str(int(window.winId())), encoding="ascii")
    timer = QTimer(interval=40)
    timer.timeout.connect(poll)
    timer.start()
    sys.exit(app.exec())


def pump(seconds=.02):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(.004)


def wait(predicate, detail, limit=4):
    end = time.monotonic() + limit
    while time.monotonic() < end:
        if predicate():
            return
        pump()
    raise AssertionError(detail)


def foreground_window(hwnd):
    if desktop_status()["locked"]:
        raise RuntimeError("The console was locked during the foreground test")
    if iconic(hwnd):
        show(hwnd, 9)
    if front() != hwnd:
        activate(hwnd)
        pump(.1)
    if front() != hwnd:
        key_event(0x12, 0, 0, 0)
        key_event(0x12, 0, 2, 0)
        activate(hwnd)
    wait(lambda: front() == hwnd, "Windows did not grant foreground to the selected window")


def set_pointer(point):
    QCursor.setPos(point)
    wait(lambda: (QCursor.pos() - point).manhattanLength() <= 2, "Windows did not deliver cursor movement")


def test_actual_menu(owner):
    # Exercise the actual context-menu entry point. A detached submenu lacks its active parent.
    serial = owner.serial
    frame = owner.pet
    frame.move(app.primaryScreen().availableGeometry().center() - QPoint(280, 140))
    pump(.18)
    hwnd = int(frame.winId())
    window_at = bind(user, "WindowFromPoint", W.HWND, W.POINT)
    get_pointer = bind(user, "GetCursorPos", W.BOOL, C.POINTER(W.POINT))
    mouse = bind(user, "mouse_event", None, W.DWORD, W.DWORD, W.DWORD, W.DWORD, C.c_size_t)
    def pointer_window():
        point = W.POINT()
        assert get_pointer(C.byref(point))
        return window_at(point)
    for dy in (0, 10, -12, 24):
        set_pointer(frame.mapToGlobal(frame.rect().center() + QPoint(0, dy)))
        if pointer_window() == hwnd:
            break
    assert pointer_window() == hwnd, "The real cursor must hit the isolated pet before right clicking"
    finished, errors = [], []
    def inspect_menu():
        try:
            root = next(w for w in app.topLevelWidgets() if isinstance(w, QMenu) and w.isVisible()
                        and any(a.text() == "配图" for a in w.actions()))
            action = next(a for a in root.actions() if a.text() == "配图")
            gallery = action.menu()
            parent_point = root.mapToGlobal(root.actionGeometry(action).center())
            for _ in range(2):
                set_pointer(parent_point)
                wait(gallery.isVisible, "Real cursor did not open the gallery submenu")
                entry = gallery.actions()[1]
                hit = gallery.mapToGlobal(gallery.actionGeometry(entry).center())
                set_pointer(hit)
                wait(lambda: gallery.preview.isVisible() and gallery.activeAction() == entry,
                     "Real cursor did not show the selected illustration")
                assert not gallery.preview.pixmap().isNull()
                set_pointer(parent_point)
                wait(lambda: not gallery.preview.isVisible(), "Illustration remained after leaving its submenu")
            assert owner.serial == serial and owner.worker is None
            finished.append(True)
        except Exception as exc:
            errors.append(exc)
        finally:
            for widget in app.topLevelWidgets():
                if isinstance(widget, QMenu) and widget.isVisible():
                    widget.close()
    QTimer.singleShot(350, inspect_menu)
    mouse(0x08, 0, 0, 0, 0)
    mouse(0x10, 0, 0, 0, 0)
    wait(lambda: bool(finished or errors), "Native right-click test did not run", limit=15)
    if errors:
        raise errors[0]
    return {"real_right_click":True, "real_cursor_hover_leave_cycles":2, "hover_chat_starts":0}


def observe_installed(expected):
    if not args.observe_pid: return
    def matches():
        hits=[]
        @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
        def inspect(h,_):
            pid=W.DWORD();owner_pid(h,C.byref(pid))
            if pid.value==args.observe_pid:
                title=C.create_unicode_buffer(128)
                user.GetWindowTextW(h,title,len(title))
                cls=C.create_unicode_buffer(128);class_name(h,cls,len(cls))
                if title.value=="Cartethyia" and "QWindowTool" in cls.value: hits.append(bool(visible(h)))
            return True
        user.EnumWindows(inspect,0)
        return hits==[expected]
    wait(matches,f"Installed PID did not become visible={expected}")

def real_window_gestures(owner):
    target=owner.copy
    bounds=target.host_rect
    assert bounds and target.isVisible()
    old=owner.pet.pos()
    target.move(bounds.center()-target.rect().center())
    owner.save_position(target)
    pump(.08)
    native_point=bind(user,"GetCursorPos",W.BOOL,C.POINTER(W.POINT))
    at=bind(user,"WindowFromPoint",W.HWND,W.POINT)
    mouse=bind(user,"mouse_event",None,W.DWORD,W.DWORD,W.DWORD,W.DWORD,C.c_size_t)
    def down():
        p=target.mapToGlobal(target.rect().center())
        set_pointer(p);pump(.03)
        physical=W.POINT();native_point(C.byref(physical))
        assert at(physical)==int(target.winId()),"Cursor must be over the isolated attached pet"
        mouse(2,0,0,0,0)
        return p
    p=down()
    try:
        for i in range(1,12):
            set_pointer(p+QPoint(i*4,i*2));pump(.024)
        pump(.24)
    finally:mouse(4,0,0,0,0)
    pump(.08)
    parked=target.pos();pump(.42)
    assert parked==target.pos() and bounds.contains(target.geometry()) and not target.physics.isActive(), dict(
        parked=parked.toTuple(), later=target.pos().toTuple(), rect=target.geometry().getRect(),
        bounds=bounds.getRect(), active=target.physics.isActive(), visible=target.isVisible(),
        foreground=int(user.GetForegroundWindow() or 0), host=int(owner.copy.host_handle or 0) if hasattr(owner.copy,"host_handle") else None)
    assert abs(target.geometry().center().x()-(p.x()+44))<=3
    p=down()
    try:
        for i in range(1,27):
            angle=math.tau*i/26
            set_pointer(p+QPoint(round(38*(math.cos(angle)-1)),round(38*math.sin(angle))))
            pump(.009)
    finally:mouse(4,0,0,0,0)
    wait(target.physics.isActive,"Real circle did not launch attached pet")
    positions=[]
    until=time.monotonic()+2.0
    while time.monotonic()<until:
        pump(.015);positions.append(target.x())
        assert bounds.contains(target.geometry())
    target.physics.stop()
    assert any(b>a+2 for a,b in zip(positions,positions[1:])) and any(b<a-2 for a,b in zip(positions,positions[1:]))
    assert owner.pet.pos()==old
    return dict(real_attached_slow_park=True,independent_desktop_position=True,real_circle_rebounded=True,span=max(positions)-min(positions))

def external_mode(area, mode):
    request = area / "requested"
    temporary = request.with_suffix(".tmp")
    temporary.write_text(mode, encoding="ascii")
    temporary.replace(request)

    def response():
        try:
            value = (area / "response").read_text(encoding="ascii")
        except OSError:
            return ""
        return value if value.startswith(mode + "/") else ""

    wait(response, "Fullscreen helper did not acknowledge " + mode)
    return int(response().partition("/")[2])


def start_external(area):
    return subprocess.Popen([sys.executable, "-X", "utf8", "-B", str(Path(__file__).resolve()),
                             "--companion-window", str(area)], creationflags=subprocess.CREATE_NO_WINDOW)


def stop_external(proc, area):
    (area / "requested").write_text("quit", encoding="ascii")
    try:
        proc.wait(4)
    except subprocess.TimeoutExpired:
        proc.terminate()
        proc.wait(4)


def native_bounds(area):
    from placement import window_placement

    flags = []
    proc = start_external(area)
    try:
        for mode in ("normal","maximized","fullscreen","normal"):
            hwnd = external_mode(area, mode)
            expected = mode == "fullscreen"
            wait(lambda: window_placement(hwnd)[1] == expected,
                 "DWM bounds disagree with native " + mode + " window")
            assert visible(hwnd) and not iconic(hwnd)
            flags.append(window_placement(hwnd)[1])
        return {"desktop_locked":desktop_status()["locked"], "external_window":True,
                "normal_fullscreen_restored":flags, "foreground_target_required":False}
    finally:
        stop_external(proc, area)


def exercise(area):
    from PySide6.QtNetwork import QLocalServer
    from app import Companion, ROOT
    from placement import window_placement
    from transport import name

    previous = front()
    previous_cursor = QCursor.pos()
    handles = codex_windows()
    assert handles, "Open the signed-in Codex desktop app before running this test"
    codex = previous if previous in handles else handles[0]
    was_minimized = bool(iconic(codex))
    owner = None
    proc = None
    result = dict(session=desktop_status(), native_codex_windows=len(handles), monitor=app.primaryScreen().name(),
                  device_pixel_ratio=app.primaryScreen().devicePixelRatio())
    def other(mode):
        hwnd = external_mode(area, mode)
        foreground_window(hwnd)
        return hwnd

    try:
        app.setWindowIcon(QIcon(str(ROOT / "art/cartethyia.ico")))
        server = QLocalServer()
        server.setSocketOptions(QLocalServer.UserAccessOption)
        assert server.listen(name("qa-foreground"))
        owner = Companion("qa-foreground", server)
        owner.tick.stop()
        owner.work.timer.stop()
        owner.config.update(muted=True, whispers=False, randomActions=False)
        desktop_position = owner.pet.pos()
        foreground_window(codex)
        rect, full, ident = window_placement(codex)
        assert rect is not None and ident == codex
        owner.setting("placement","desktop")
        assert owner.pet.isVisible() and not owner.copy.isVisible()
        owner.setting("placement","codex")
        wait(lambda: owner.pet.isVisible() and rect.contains(owner.pet.geometry()), "Codex view outside its real window")
        owner.setting("placement","both")
        wait(lambda: owner.pet.isVisible() and owner.copy.isVisible() and rect.contains(owner.copy.geometry()),
             "Dual views not visible inside the expected bounds")
        assert owner.pet.pos() == desktop_position
        wait(lambda: owner.copy.pixmap() is not None and not owner.copy.pixmap().isNull(), "Dual view has no rendered frame")
        result["real_window_visible_counts"] = [1, 1, 2]
        result["codex_window_logical_size"] = [rect.width(), rect.height()]
        result["cursor_drag"]=real_window_gestures(owner)
        owner.pet_click()
        shared = owner.card
        owner.card.input.setText("Synthetic shared draft")
        owner.card.close_card()
        foreground_window(codex)
        point = owner.copy.rect().center()
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtGui import QMouseEvent
        event = QMouseEvent(QEvent.MouseButtonPress, QPointF(point), QPointF(owner.copy.mapToGlobal(point)),
                            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        QApplication.sendEvent(owner.copy, event)
        event=QMouseEvent(QEvent.MouseButtonRelease,QPointF(point),QPointF(owner.copy.mapToGlobal(point)),Qt.LeftButton,Qt.NoButton,Qt.NoModifier)
        QApplication.sendEvent(owner.copy,event)
        assert owner.card is shared and owner.card_pet is owner.copy and owner.card.input.text() == "Synthetic shared draft"
        assert owner.copy.owner.work is owner.work and owner.copy.owner.history is owner.history
        owner.card.close_card()
        result["shared_draft_history_and_work"] = True

        foreground_window(codex)
        proc = start_external(area)
        external = other("normal")
        wait(lambda: not owner.copy.isVisible() and owner.pet.isVisible(), "Attached pet did not leave with Codex")
        assert not window_placement(external)[1]
        owner.setting("placement", "codex")
        wait(lambda: not owner.pet.isVisible(), "Codex-only pet remained on unrelated window")
        foreground_window(codex)
        wait(lambda: owner.pet.isVisible(), "Codex-only view did not return")
        owner.setting("placement","both")
        wait(lambda: owner.copy.isVisible(), "Attached view did not return")
        show(codex, 6)
        wait(lambda: not owner.copy.isVisible(), "Codex minimize did not hide the attached view")
        foreground_window(codex)
        wait(lambda: owner.copy.isVisible(), "Codex restore did not restore the attached view")
        owner.setting("hideFullscreen", True)
        maximized=other("maximized")
        wait(lambda:not window_placement(maximized)[1] and owner.pet.isVisible(),"Ordinary maximized window incorrectly suppressed desktop pet")
        result["ordinary_maximize_visible"]=True
        fullscreen = other("fullscreen")
        wait(lambda: window_placement(fullscreen)[1], "External window did not genuinely cover its physical monitor")
        observe_installed(False)
        wait(lambda: not owner.pet.isVisible() and not owner.copy.isVisible() and not owner.pet.frame.isActive(),
             "Pets did not hide for a real external fullscreen window")
        owner.setting("hideFullscreen", False)
        wait(owner.pet.isVisible, "Disabled fullscreen hiding did not restore the desktop pet")
        owner.setting("hideFullscreen", True)
        wait(lambda: not owner.pet.isVisible(), "Re-enabling fullscreen hiding did not take effect")
        normal = other("normal")
        observe_installed(True)
        if args.observe_pid: result["observed_installed_pid"]=args.observe_pid
        wait(lambda: not window_placement(normal)[1] and owner.pet.isVisible() and owner.pet.frame.isActive(),
             "Leaving actual fullscreen did not restore pets")
        foreground_window(codex)
        wait(lambda: owner.copy.isVisible(), "Switching back to Codex did not restore the second view")
        result.update(foreground_switch=True, codex_minimize_restore=True,
                      external_native_fullscreen_enter_exit=True, fullscreen_preference_live=True)
        result.update(test_actual_menu(owner))
        assert not desktop_status()["locked"]
        return result
    finally:
        if proc is not None:
            stop_external(proc, area)
        if owner:
            owner.shutdown()
            for widget in app.topLevelWidgets():
                widget.hide()
            for db in (owner.work.history.db, owner.work.history.meta_db):
                if db:
                    db.close()
            owner.work.rollouts.close()
        if not desktop_status()["locked"]:
            if was_minimized:
                show(codex, 6)
            if previous and previous != codex and visible(previous):
                activate(previous)
            QCursor.setPos(previous_cursor)


status = desktop_status()
if not args.bounds_only and (status["locked"] or not status["active"] or not status["foreground_available"]):
    print(json.dumps(dict(status="needs_unlocked_foreground", **status)))
    sys.exit(3)
with tempfile.TemporaryDirectory(prefix="cart-foreground-") as folder:
    folder = Path(folder)
    os.environ.update(LOCALAPPDATA=str(folder), CODEX_HOME=str(folder / "codex"))
    (folder / "codex/sessions").mkdir(parents=True)
    result = native_bounds(folder) if args.bounds_only else exercise(folder)
if args.output:
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
print(json.dumps(result))
