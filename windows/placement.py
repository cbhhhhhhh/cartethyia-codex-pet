"""Map the foreground Win32 window's physical bounds to its Qt screen."""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import PureWindowsPath
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QLabel
from pet import MotionSurface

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
frame_bounds = bind(C.WinDLL("dwmapi"), "DwmGetWindowAttribute", W.LONG,
                    W.HWND, W.DWORD, C.POINTER(W.RECT), W.DWORD)
monitor = bind(user,"MonitorFromWindow",W.HANDLE,W.HWND,W.DWORD)
get_monitor = bind(user,"GetMonitorInfoW",W.BOOL,W.HANDLE,C.POINTER(Monitor))
open_process = bind(kernel,"OpenProcess",W.HANDLE,W.DWORD,W.BOOL,W.DWORD)
process_name = bind(kernel,"QueryFullProcessImageNameW",W.BOOL,W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD))
close = bind(kernel,"CloseHandle",W.BOOL,W.HANDLE)
visible = bind(user,"IsWindowVisible",W.BOOL,W.HWND)
minimized = bind(user,"IsIconic",W.BOOL,W.HWND)
maximized = bind(user,"IsZoomed",W.BOOL,W.HWND)
window_style = bind(user,"GetWindowLongPtrW",C.c_ssize_t,W.HWND,C.c_int)
window_class = bind(user,"GetClassNameW",C.c_int,W.HWND,W.LPWSTR,C.c_int)


def foreground(previous):
    hwnd = front()
    pid = W.DWORD()
    get_pid(hwnd,C.byref(pid))
    return window_placement(previous if pid.value == os.getpid() else hwnd)


def window_placement(hwnd):
    if not hwnd or not visible(hwnd) or minimized(hwnd):
        return None,False,None
    rect, info = W.RECT(), Monitor()
    info.size = C.sizeof(info)
    if not get_rect(hwnd,C.byref(rect)) or not get_monitor(monitor(hwnd,2),C.byref(info)):
        return None,False,None
    pid = W.DWORD()
    get_pid(hwnd, C.byref(pid))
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
    # Exclude invisible resize borders when comparing a maximized window with the display.
    visual = W.RECT()
    if frame_bounds(hwnd, 9, C.byref(visual), C.sizeof(visual)) == 0 and visual.right > visual.left:
        rect = visual
    m = info.rect
    name = C.create_unicode_buffer(256)
    window_class(hwnd,name,256)
    if exe!="codex.exe" and not (exe=="chatgpt.exe" and "openai.codex_" in location):
        full = rect.left <= m.left and rect.top <= m.top and rect.right >= m.right and rect.bottom >= m.bottom
        caption=0x00c00000  # WS_CAPTION is removed by native borderless fullscreen.
        framed_maximum=maximized(hwnd) and window_style(hwnd,-16) & caption == caption
        return None, full and not framed_maximum and name.value not in ("Progman","WorkerW","Shell_TrayWnd"), hwnd
    # Qt can expose the monitor's EDID name, while Win32 returns a GDI device name.
    # The Windows Qt backend preserves each native monitor origin in its virtual desktop.
    origin = QPoint(m.left, m.top)
    screen = next((s for s in QGuiApplication.screens() if s.geometry().topLeft() == origin), None)
    if not screen:
        return None,False,hwnd
    scale, area = screen.devicePixelRatio(), screen.geometry()
    logical = QRect(area.x()+round((rect.left-m.left)/scale),area.y()+round((rect.top-m.top)/scale),
                 round((rect.right-rect.left)/scale),round((rect.bottom-rect.top)/scale))
    shown=logical.intersected(screen.availableGeometry())
    return (shown if not shown.isEmpty() else None),False,hwnd


class CompanionCopy(MotionSurface):
    def __init__(self, owner):
        super().__init__(owner.config)
        self.owner=owner
        self.setWindowTitle("Cartethyia · Codex")
        self.picture=QPixmap()

    def setPixmap(self, frame):
        self.picture=frame
        self.update()

    def pixmap(self):
        return self.picture

    def paintEvent(self,event):
        if not self.picture.isNull():
            painter=QPainter(self)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            from pet import film_rect
            painter.drawPixmap(film_rect(self) if self.owner.pet.film else self.rect(),self.picture)
            painter.end()
