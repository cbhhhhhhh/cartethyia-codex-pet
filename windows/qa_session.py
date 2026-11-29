"""Read native Windows x64 console state without accessing window titles or user content."""
import ctypes as C
from ctypes import wintypes as W
import os
import struct

user = C.WinDLL("user32", use_last_error=True)
kernel = C.WinDLL("kernel32", use_last_error=True)
wts = C.WinDLL("wtsapi32", use_last_error=True)

def bind(lib, name, result, *args):
    function = getattr(lib, name)
    function.restype, function.argtypes = result, args
    return function


front = bind(user, "GetForegroundWindow", W.HWND)
query = bind(wts, "WTSQuerySessionInformationW", W.BOOL, W.HANDLE, W.DWORD, C.c_int,
             C.POINTER(C.c_void_p), C.POINTER(W.DWORD))
free = bind(wts, "WTSFreeMemory", None, C.c_void_p)


def desktop_status():
    sid = W.DWORD()
    if not kernel.ProcessIdToSessionId(os.getpid(), C.byref(sid)):
        raise C.WinError(C.get_last_error())
    buf, size = C.c_void_p(), W.DWORD()
    if not query(None, sid.value, 25, C.byref(buf), C.byref(size)):
        raise C.WinError(C.get_last_error())
    try:
        level, _, reported, state, flags = struct.unpack("<IIIII", C.string_at(buf, 20))
        assert level == 1 and reported == sid.value and flags in (0, 1)
    finally:
        free(buf)
    return dict(session=sid.value, locked=flags == 0, active=state == 0,
                foreground_available=bool(front()))
