"""Offer only known downloaded 0.2.x runtime assets for explicit recycling."""
import ctypes
from ctypes import wintypes
from common import DATA

NAMES = ("qwen2.5-1.5b-instruct-q4_k_m.gguf", "Qwen3VL-2B-Instruct-Q4_K_M.gguf",
         "mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf", "llama-b12675-cpu", "llama-b12675-vulkan", "cpu.zip", "vulkan.zip")


def assets():
    root = DATA / "runtime"
    if not root.is_dir() or root.is_symlink() or root.is_junction():
        return []
    return [root/name for name in NAMES if (root/name).exists() and not (root/name).is_symlink()
            and not (root/name).is_junction() and (root/name).resolve().parent == root.resolve()]


def size(paths):
    return sum(f.stat().st_size for p in paths for f in (p.rglob("*") if p.is_dir() else [p]) if f.is_file())


def recycle(paths, hwnd):
    valid = set(assets())
    if not paths or not set(paths).issubset(valid):
        raise ValueError("旧模型目录已变化，请重新打开设置")
    return recycle_verified(paths, hwnd)


def recycle_verified(paths, hwnd=0):
    class Operation(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("aborted", wintypes.BOOL),
                    ("mappings", wintypes.LPVOID), ("title", wintypes.LPCWSTR)]
    source = "\0".join(str(p.resolve()) for p in paths) + "\0\0"
    req = Operation(hwnd, 3, source, None, 0x40 | 0x10 | 0x400 | 4, False, None, None)
    result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(req))
    if result or req.aborted:
        raise OSError("未能将所选资源移入回收站")
