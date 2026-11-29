"""Map the foreground Win32 window's physical bounds to its Qt screen."""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import PureWindowsPath
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel
from pet import FLAGS

user = C.WinDLL("user32", use_last_error=True)
kernel = C.WinDLL("kernel32", use_last_error=True)


def bind(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.argtypes, fn.restype = args, result
    return fn


class Monitor(C.Structure):
    _fields_ = [("size", W.DWORD), ("rect", W.RECT), ("work", W.RECT),
                ("flags", W.DWORD), ("name", W.WCHAR * 32)]


front = bind(user,"GetForegroundWindow",W.HWND)
get_pid = bind(user,"GetWindowThreadProcessId",W.DWORD,W.HWND,C.POINTER(W.DWORD))
get_rect = bind(user,"GetWindowRect",W.BOOL,W.HWND,C.POINTER(W.RECT))
monitor = bind(user,"MonitorFromWindow",W.HANDLE,W.HWND,W.DWORD)
get_monitor = bind(user,"GetMonitorInfoW",W.BOOL,W.HANDLE,C.POINTER(Monitor))
open_process = bind(kernel,"OpenProcess",W.HANDLE,W.DWORD,W.BOOL,W.DWORD)
process_name = bind(kernel,"QueryFullProcessImageNameW",W.BOOL,W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD))
close = bind(kernel,"CloseHandle",W.BOOL,W.HANDLE)
visible = bind(user,"IsWindowVisible",W.BOOL,W.HWND)
minimized = bind(user,"IsIconic",W.BOOL,W.HWND)
window_class = bind(user,"GetClassNameW",C.c_int,W.HWND,W.LPWSTR,C.c_int)


def foreground(previous):
    hwnd = front()
    pid = W.DWORD()
    get_pid(hwnd,C.byref(pid))
    if pid.value == os.getpid():
        hwnd = previous
        get_pid(hwnd,C.byref(pid))
    if not hwnd or not visible(hwnd) or minimized(hwnd):
        return None,False,None
    rect, info = W.RECT(), Monitor()
    info.size = C.sizeof(info)
    if not get_rect(hwnd,C.byref(rect)) or not get_monitor(monitor(hwnd,2),C.byref(info)):
        return None,False,None
    handle = open_process(0x1000,False,pid)
    exe = ""
    location = ""
    if handle:
        try:
            path, length = C.create_unicode_buffer(32768), W.DWORD(32768)
            if process_name(handle,0,path,C.byref(length)):
                location = path.value.lower()
                exe = PureWindowsPath(location).name
        finally:
            close(handle)
    m = info.rect
    name = C.create_unicode_buffer(256)
    window_class(hwnd,name,256)
    if exe!="codex.exe" and not (exe=="chatgpt.exe" and "openai.codex_" in location):
        full = rect.left <= m.left and rect.top <= m.top and rect.right >= m.right and rect.bottom >= m.bottom
        return None, full and name.value not in ("Progman","WorkerW","Shell_TrayWnd"), hwnd
    screen = next((s for s in QGuiApplication.screens() if s.name().lower()==info.name.lower()), None)
    if not screen:
        return None,False,hwnd
    scale, area = screen.devicePixelRatio(), screen.geometry()
    return QRect(area.x()+round((rect.left-m.left)/scale),area.y()+round((rect.top-m.top)/scale),
                 round((rect.right-rect.left)/scale),round((rect.bottom-rect.top)/scale)),False,hwnd


class CompanionCopy(QLabel):
    def __init__(self, owner):
        super().__init__(None,FLAGS | Qt.WindowDoesNotAcceptFocus)
        self.owner = owner
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setScaledContents(True)

    def bounds(self):
        return self.screen().availableGeometry()

    def mousePressEvent(self, event):
        self.owner.card_pet = self
        if event.button()==Qt.RightButton:
            self.owner.menu(event.globalPosition().toPoint())
        elif event.button()==Qt.LeftButton:
            self.owner.compose()
