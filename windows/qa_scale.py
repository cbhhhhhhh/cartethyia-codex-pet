"""Native Qt layered HWNDs at 100/150/200 percent on the attached Windows display."""
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

if sys.argv[1]!="--child":
    install=Path(sys.argv[1]).resolve()
    out=Path(sys.argv[2]).resolve()
    out.mkdir(parents=True,exist_ok=True)
    exe=install/"runtime/python.exe"
    scale=float(subprocess.check_output([exe,"-c","from PySide6.QtWidgets import QApplication; a=QApplication([]); print(a.primaryScreen().devicePixelRatio())"],text=True))
    for ratio in (1.,1.5,2.):
        env=dict(os.environ,QT_SCALE_FACTOR=str(ratio/scale))
        subprocess.run([exe,"-X","utf8","-B",__file__,"--child",str(ratio),str(out/f"{int(ratio*100)}.json")],env=env,check=True)
    raise SystemExit(0)
ratio=float(sys.argv[2])
with tempfile.TemporaryDirectory(prefix="cart-dpi-") as folder:
    os.environ.update(LOCALAPPDATA=folder,CODEX_HOME=folder)
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QRect
    from pet import Pet
    from common import ROOT,read
    qt=QApplication([])
    cfg=read(ROOT/"examples/config.json",{});cfg["randomActions"]=False
    pet=Pet(cfg)
    pet.move(qt.primaryScreen().availableGeometry().center()-pet.rect().center())
    pet.show()
    for _ in range(15):qt.processEvents();time.sleep(.01)
    hwnd=int(pet.winId())
    user=C.WinDLL("user32",use_last_error=True)
    def fn(name,result,*args):
        f=getattr(user,name);f.restype=result;f.argtypes=args
        return f
    rect=W.RECT()
    get_rect=fn("GetWindowRect",W.BOOL,W.HWND,C.POINTER(W.RECT));get_rect(hwnd,C.byref(rect))
    create=fn("CreateWindowExW",W.HWND,W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,C.c_int,C.c_int,C.c_int,C.c_int,W.HWND,W.HMENU,W.HINSTANCE,C.c_void_p)
    position=fn("SetWindowPos",W.BOOL,W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT)
    at=fn("WindowFromPoint",W.HWND,W.POINT)
    w,h=rect.right-rect.left,rect.bottom-rect.top
    sink=create(0x80,"Button","Cartethyia DPI underlay",0x90000000,rect.left,rect.top,w,h,None,None,None,None)
    assert sink
    try:
        position(sink,hwnd,rect.left,rect.top,w,h,0x50)
        native_dpi=fn("GetDpiForWindow",W.UINT,W.HWND)(hwnd)
        assert abs(pet.devicePixelRatioF()-ratio)<.025
        assert abs(w-pet.width()*ratio)<=2 and abs(h-pet.height()*ratio)<=2
        assert at(W.POINT(rect.left+1,rect.top+1))==sink,"Transparent corner intercepted HWND hit"
        assert at(W.POINT((rect.left+rect.right)//2,(rect.top+rect.bottom)//2))==hwnd,"Body was not hittable"
        if getattr(pet,"film",None):
            key=pet.film.ids["bow"]
            pet.play(key)
            end=time.monotonic()+8
            while time.monotonic()<end:
                qt.processEvents()
                pet.grab()
                shown=pet.film.timeline.shown
                if shown and shown.request.key==key and shown.frame>=3:break
                time.sleep(.01)
            assert shown and shown.request.key==key and shown.frame>=3
            assert pet.film.image.width()==pet.film.side and abs(pet.film.side-w)<=2
            media=dict(nativeFilmSide=pet.film.side,actualActionFrame=shown.frame)
        else:
            assert pet.image().width()==384
            pet.play("提裙行骑士礼")
            assert pet.image().width()==288
            media=dict(hd_tile_width=384,clip_cell_width=288)
        area=QRect(35,30,600,410);pet.host_rect=area
        for pt in (area.topLeft()-pet.rect().center(),area.bottomRight()):
            pet.move(pt);pet.constrain();assert area.contains(pet.geometry())
        report=dict(qt_device_ratio=ratio,os_hwnd_dpi=native_dpi,monitor=pet.screen().name(),logical_size=[pet.width(),pet.height()],
                    physical_window=[w,h],hit_body=True,transparent_underlay=True,owner_edges=True,**media,
                    scale_origin="native monitor DPI multiplied by per-process Qt scale")
        if "--native" in sys.argv[4:]:
            assert native_dpi == round(96 * ratio) and not os.environ.get("QT_SCALE_FACTOR")
            report["scale_origin"] = "Windows Settings display scale on the attached physical monitor"
        Path(sys.argv[3]).write_text(json.dumps(report,indent=2),encoding="utf8")
        print(json.dumps(report),flush=True)
    finally:fn("DestroyWindow",W.BOOL,W.HWND)(sink)
