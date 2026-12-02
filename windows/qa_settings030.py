"""Exercise the installed Qt settings, character UI and delayed real HTTP stream with synthetic data."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time

parser = argparse.ArgumentParser()
parser.add_argument("install", type=Path)
parser.add_argument("out", type=Path)
parser.add_argument("--screens", type=int, help="Capture every settings state on the actual monitor at the given Windows scale")
args = parser.parse_args()
root, out = args.install.resolve(), args.out.resolve()
out.mkdir(parents=True,exist_ok=True)
sys.path[:0] = [str(root/"windows"), str(root/"src")]
scratch = tempfile.TemporaryDirectory(prefix="petplus-settings-")
os.environ.update(LOCALAPPDATA=scratch.name,CODEX_HOME=str(Path(scratch.name)/"codex"))
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontDatabase, QFontInfo, QIcon
from PySide6.QtWidgets import QApplication, QMenu
from app import Companion, QLocalServer
from common import read
import characters
import roles

app = QApplication([])
app.setQuitOnLastWindowClosed(False)
app.setApplicationName("Codex Pet Plus")
app.setApplicationVersion("0.3.0")
app.setWindowIcon(QIcon(str(root/"art/cartethyia.ico")))
font = QFontDatabase.addApplicationFont(str(root/"art/fonts/LXGWWenKai-Regular.ttf"))
assert "LXGW WenKai" in QFontDatabase.applicationFontFamilies(font)
owner = Companion("settings-check",QLocalServer())
owner.tick.stop()
owner.open_settings()
win = owner.settings

def pump(seconds=.08):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        app.processEvents()
        time.sleep(.004)

def until(fn,timeout=12):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        pump(.012)
        if fn(): return
    raise AssertionError("Timed out waiting for "+str(fn))

def choose(key,value):
    combo=win.fields[key]
    combo.setCurrentIndex(combo.findData(value))
    pump(.03)

def native_frame(widget, dest):
    import ctypes as C
    from ctypes import wintypes as W
    from PySide6.QtGui import QImage
    user, gdi = C.windll.user32,C.windll.gdi32
    hwnd=W.HWND(int(widget.winId()))
    r=W.RECT()
    assert user.GetWindowRect(hwnd,C.byref(r))
    width,height=r.right-r.left,r.bottom-r.top
    class Header(C.Structure):
        _fields_ = [("size",W.DWORD),("width",W.LONG),("height",W.LONG),("planes",W.WORD),
                    ("bits",W.WORD),("compression",W.DWORD),("image_size",W.DWORD),("xppm",W.LONG),
                    ("yppm",W.LONG),("used",W.DWORD),("important",W.DWORD)]
    user.GetWindowDC.restype=W.HDC
    gdi.CreateCompatibleDC.restype=W.HDC
    gdi.CreateDIBSection.restype=W.HBITMAP
    gdi.SelectObject.restype=W.HANDLE
    target=W.HDC(user.GetWindowDC(hwnd))
    mem=W.HDC(gdi.CreateCompatibleDC(target))
    info=Header(C.sizeof(Header),width,-height,1,32)
    data=C.c_void_p()
    bitmap=W.HBITMAP(gdi.CreateDIBSection(mem,C.byref(info),0,C.byref(data),None,0))
    previous=W.HANDLE(gdi.SelectObject(mem,bitmap))
    try:
        assert user.PrintWindow(hwnd,mem,2)
        blob=C.string_at(data,width*height*4)
        image=QImage(blob,width,height,width*4,QImage.Format_RGB32)
        frame=W.RECT()
        if C.windll.dwmapi.DwmGetWindowAttribute(hwnd,9,C.byref(frame),C.sizeof(frame))==0 and frame.right>frame.left:
            image=image.copy(frame.left-r.left,frame.top-r.top,frame.right-frame.left,frame.bottom-frame.top)
        assert len(set(blob[::127]))>8 and image.save(str(dest))
    finally:
        gdi.SelectObject(mem,previous);gdi.DeleteObject(bitmap);gdi.DeleteDC(mem);user.ReleaseDC(hwnd,target)


def capture(label):
    pump(.14)
    if args.screens:
        import ctypes
        dpi=ctypes.windll.user32.GetDpiForWindow(int(win.winId()))
        assert dpi==round(args.screens*.96), (dpi,args.screens)
        assert not os.getenv("QT_SCALE_FACTOR")
        img=win.grab()
        assert img.devicePixelRatio()==args.screens/100
        native_frame(win,out/(label+".png"))

class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        assert self.path=="/v1/models"
        self.server.model_auth=self.headers.get("Authorization")
        self.send_response(200);self.end_headers()
        self.wfile.write(b'{"data":[{"id":"paper-model"}]}')
    def do_POST(self):
        req=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(req)
        body=json.dumps(dict(text="纸船开始，回答完成。",action="waving",emotion="happy"),ensure_ascii=False)
        self.send_response(200);self.send_header("Content-Type","text/event-stream");self.end_headers()
        try:
            for idx,chunk in enumerate((body[:14],body[14:])):
                raw=json.dumps({"choices":[{"delta":{"content":chunk}}]})
                self.wfile.write(("data: "+raw+"\n\n").encode());self.wfile.flush()
                if idx==0 and self.server.pause: self.server.release.wait(5)
            self.wfile.write(b"data: [DONE]\n\n");self.wfile.flush()
        except OSError: pass

server=ThreadingHTTPServer(("127.0.0.1",0),Fixture)
server.requests=[];server.release=threading.Event();server.pause=False
threading.Thread(target=server.serve_forever,daemon=True).start()
report={}
try:
    assert [win.tabs.tabText(i) for i in range(7)]==["桌面","运动","聊天","模型","环境","声音与提醒","动作"]
    assert win.tabs.currentIndex()==0 and owner.pet.height()==144 and owner.pet.width()==133
    assert owner.config["chatSource"]=="off" and not owner.config["chat"]
    for i,slug in enumerate(("desktop","motion","chat","model-off","environment","sound","actions")):
        win.tabs.setCurrentIndex(i);pump()
        if i==5: until(lambda:win.fields["voiceName"].count()>1)
        capture(slug)
    assert set(roles.available()) >= {"cartethyia","lily"}
    assert all(c.count()==118 for c in win.mapping_fields.values())
    owner.open_library()
    lib=owner.library
    lib.list.setCurrentRow(next(i for i in range(lib.list.count()) if lib.list.item(i).data(Qt.UserRole)=="lily"))
    lib.actions.setCurrentIndex(18);pump(.08)
    before=lib.preview.pixmap().toImage()
    pump(.45)
    assert not before.isNull() and before!=lib.preview.pixmap().toImage()
    assert owner.config["pack"]=="cartethyia"
    lib.hide()
    win.tabs.setCurrentIndex(2)
    persona="纸船角色甲\n第二行是合成文字"
    editor=win.fields["persona"]
    QApplication.clipboard().setText(persona);editor.selectAll();editor.paste()
    assert owner.config["persona"]==persona and editor.document().isUndoAvailable()
    editor.undo();editor.redo()
    win.fields["chatImages"].click()
    assert win.fields["chatImageLimit"].isHidden()
    win.fields["chatImages"].click()
    assert not win.fields["chatImageLimit"].isHidden()
    owner.setting("blockedWords","")
    key=next(iter(owner.pet.clips))
    map1=win.mapping_fields["working"]
    map1.setCurrentIndex(map1.findData("clip:"+key))
    win.tabs.setCurrentIndex(3);choose("chatSource","api")
    assert owner.config["chat"] and not win.model_rows["url"].isHidden()
    owner.setting("apiURL",f"http://127.0.0.1:{server.server_port}/v1");owner.setting("apiModel","paper-model")
    capture("model-api")
    choose("whisperSource","api");choose("chatSource","codex")
    assert win.model_rows["apiModel"].isHidden() and not win.model_rows["whisperApiModel"].isHidden()
    capture("model-mixed")
    choose("chatSource","api");choose("whisperSource","codex")
    assert not win.model_rows["apiModel"].isHidden() and not win.model_rows["whisperCodexModel"].isHidden()
    choose("whisperSource","inherit")
    from win_credentials import get_key,save_key
    origin=f"http://127.0.0.1:{server.server_port}"
    assert not get_key(origin)
    try:
        win.password.setText("synthetic-paper-key")
        win.save_secret()
        assert not win.password.text() and get_key(origin)=="synthetic-paper-key"
        win.request_models("api")
        until(lambda:server.model_auth=="Bearer synthetic-paper-key" if hasattr(server,"model_auth") else False)
    finally:
        save_key(origin,"")
    assert not get_key(origin)
    win.request_models("api");until(lambda:"读取到 1" in win.model_status.text())
    win.tabs.setCurrentIndex(1);win.close();owner.open_settings()
    assert owner.settings is win and win.tabs.currentIndex()==1
    win.hide()
    menu=QMenu();owner.fill_menu(menu)
    labels=[action.text() for action in menu.actions()]
    assert labels[:3]==["对话","碎碎念","角色库…"]
    menu.actions()[0].trigger();assert owner.card.mode=="input"
    assert QFontInfo(owner.card.input.font()).family()=="LXGW WenKai" and QFontInfo(owner.card.body.font()).family()=="LXGW WenKai"
    owner.card.close_card()
    menu.actions()[1].trigger();until(lambda:owner.cancel is None)
    assert owner.card.mode=="reply" and not owner.history
    owner.end_notice()
    image=str(characters.root("cartethyia")/"portraits/calm-0.png")
    owner.chat("半途附件测试",image)
    until(lambda:owner.cancel is None)
    assert len(owner.history)==1 and Path(owner.history[0]["image"]).is_file()
    keep=owner.history[0]["image"]
    server.pause=True;owner.chat("延迟分片测试",image)
    until(lambda:bool(owner.partial))
    old=owner.serial
    owner.card.input.setText("甲的草稿");owner.card.photo=image
    owner.select_role("lily")
    assert not owner.history and not owner.card.photo and not owner.card.input.text() and not owner.partial
    assert owner.config["persona"]==roles.info("lily")["persona"]
    assert win.mapping_fields["working"].currentData()=="running" and len(owner.pet.clips)==109
    owner.setting("persona","纸船角色乙");owner.setting("blockedWords","")
    owner.mapping("working","waving")
    owner.select_role("cartethyia")
    server.release.set();pump(.4)
    owner.delta(old,"迟到");owner.answer(old,{"text":"迟到"},"")
    assert len(owner.history)==1 and owner.history[0]["image"]==keep and owner.config["persona"]==persona
    assert owner.config["mapping"]["working"]=="clip:"+key and not owner.card.photo and not owner.partial
    assert not list((owner.folder/"characters/lily").glob("images/*"))
    owner.select_role("lily");assert owner.config["persona"]=="纸船角色乙" and owner.config["mapping"]["working"]=="waving"
    server.pause=False;owner.chat("乙的合成问题",None);until(lambda:owner.cancel is None)
    assert len(owner.history)==1 and "纸船角色乙" in server.requests[-1]["messages"][0]["content"]
    assert "延迟分片测试" not in json.dumps(server.requests[-1],ensure_ascii=False)
    assert any(isinstance(req["messages"][-1]["content"],list) for req in server.requests)
    profile=roles.load_profile(owner.cfgfile)
    roles.select(profile,"cartethyia")
    assert profile["persona"]==persona and profile["mapping"]["working"]=="clip:"+key
    assert read(owner.folder/"characters/lily/history.json",[])[0]["user"]=="乙的合成问题"
    owner.setting("chatSource","off")
    owner.fill_menu(menu)
    next(a for a in menu.actions() if a.text()=="选择聊天方式…").trigger()
    assert win.tabs.currentIndex()==3 and win.isVisible()
    win.tabs.setCurrentIndex(1)
    next(a for a in menu.actions() if a.text()=="设置").trigger()
    assert win.tabs.currentIndex()==1
    owner.compose()
    assert win.tabs.currentIndex()==3
    report=dict(pages=7,illustrated_states=9,voice_choices=win.fields["voiceName"].count(),
                font="LXGW WenKai",height_144_width_133=True,preview_independent=True,
                settings_singleton=True,multiline_paste_undo=True,conditional_limits=True,
                model_routes_both_mixes=True,credential_manager_origin_and_clear=True,explicit_model_list=True,menu_chat_whisper=True,
                role_roundtrip=True,late_stream_dropped=True,isolated_images_history_persona_mapping=True,
                blocked_words_clear=True,loopback_stream_image=True,screen_percent=args.screens)
    (out/"summary.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(report),flush=True)
finally:
    server.release.set();server.shutdown()
    owner.shutdown()
    for widget in app.topLevelWidgets():widget.hide()
    scratch.cleanup()
