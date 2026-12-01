"""Exercise the installed renderer, placements, priorities and migration with synthetic data."""
import argparse
import ctypes
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

parser=argparse.ArgumentParser()
parser.add_argument("output",type=Path)
parser.add_argument("--screens",action="store_true")
args=parser.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
repo=Path(__file__).resolve().parents[1]
sys.path.append(str(Path(__file__).resolve().parent))
from qa_session import desktop_status
scratch=tempfile.TemporaryDirectory(prefix="cart-render-")
os.environ.update(LOCALAPPDATA=scratch.name,CODEX_HOME=str(Path(scratch.name)/"codex"))
from PySide6.QtCore import QEvent,QPoint,QPointF,QRect,Qt
from PySide6.QtGui import QColor,QFontInfo,QImage,QMouseEvent,QPainter,QPixmap
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import QApplication,QScrollArea,QTextEdit
import app as host
from common import CODEX,DATA,ROOT,read,write
from pet import Pet
from dialogue import Rules,behavior,scene_picture,eligible_pictures,gallery

qt=QApplication([])
qt.setQuitOnLastWindowClosed(False)
qt.setStyleSheet(host.STYLE)
stored=DATA/"profiles/parity/config.json"
write(stored,dict(replyArt=False,whisperImages=True,randomActions=False,asleep=False))
owner=host.Companion("parity",QLocalServer())
pet=owner.pet
owner.tick.stop()
owner.work.timer.stop()
pet.show()
result={}
def pump(s=.03):
    stop=time.monotonic()+s
    while time.monotonic()<stop:
        qt.processEvents()
        time.sleep(.003)
def deliver(surface,kind,pos,button,buttons):
    event=QMouseEvent(kind,QPointF(surface.mapFromGlobal(pos)),QPointF(pos),button,buttons,Qt.NoModifier)
    QApplication.sendEvent(surface,event)
def drag(surface,points,pause=.0,double=False):
    deliver(surface,QEvent.MouseButtonDblClick if double else QEvent.MouseButtonPress,points[0],Qt.LeftButton,Qt.LeftButton)
    for pos in points[1:]:
        deliver(surface,QEvent.MouseMove,pos,Qt.NoButton,Qt.LeftButton)
        pump(.007)
    if pause: pump(pause)
    deliver(surface,QEvent.MouseButtonRelease,points[-1],Qt.LeftButton,Qt.NoButton)
def stage(stage,thread="root",turn="one",task=""):
    data=dict(state=stage,thread=thread,turn=turn,task=task,tool="",progress="",since=time.monotonic())
    owner.work.last=data
    owner.state(data)
def check_world():
    assert not owner.config["chatImages"] and owner.config["whisperImages"]
    owner.open_settings()
    field=owner.settings.findChild(QTextEdit)
    field.setFocus()
    field.selectAll()
    text="纸船小骑士\n保留这行中文。"
    # Clipboard in this test holds synthetic text only. Restore the user's clipboard afterward.
    unlocked=not desktop_status()["locked"]
    if unlocked:
        from ctypes import wintypes
        user=ctypes.windll.user32
        user.GetForegroundWindow.restype=wintypes.HWND
        user.SetForegroundWindow.argtypes=[wintypes.HWND]
        user.keybd_event.argtypes=[wintypes.BYTE,wintypes.BYTE,wintypes.DWORD,ctypes.c_size_t]
        hwnd=int(owner.settings.winId())
        previous=user.GetForegroundWindow()
        owner.settings.raise_()
        owner.settings.activateWindow()
        user.SetForegroundWindow(hwnd)
        pump(.12)
        if user.GetForegroundWindow()!=hwnd:
            user.keybd_event(0x12,0,0,0)
            user.keybd_event(0x12,0,2,0)
            user.SetForegroundWindow(hwnd)
            pump(.15)
        field.setFocus()
        assert user.GetForegroundWindow()==hwnd and qt.focusWidget() is field
        clipboard=qt.clipboard()
        ole=ctypes.OleDLL("ole32")
        original=ctypes.c_void_p()
        ole.OleGetClipboard(ctypes.byref(original))
        try:
            clipboard.setText(text)
            assert user.GetForegroundWindow()==hwnd and qt.focusWidget() is field
            for key,flags in ((0x11,0),(ord("V"),0),(ord("V"),2),(0x11,2)):
                user.keybd_event(key,0,flags,0)
            pump(.15)
            assert field.toPlainText()==text and read(stored,{})["persona"]==text
        finally:
            for attempt in range(30):
                try:
                    ole.OleSetClipboard(original)
                    break
                except OSError:
                    if attempt == 29:
                        raise
                    pump(.05)
            if original.value:
                vtable=ctypes.cast(original,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
                ctypes.WINFUNCTYPE(ctypes.c_ulong,ctypes.c_void_p)(vtable[2])(original)
            if previous and user.GetForegroundWindow()==hwnd:
                user.SetForegroundWindow(previous)
    else:
        field.setPlainText(text)
        assert read(stored,{})["persona"]==text
    owner.settings.close()
    assert pet.image().width()==384 and pet.image().height()==416
    custom=CODEX/"pets"/"paper"
    custom.mkdir(parents=True)
    pixels=QImage(1536,1872,QImage.Format_ARGB32); pixels.fill(QColor("#51aa88"))
    assert pixels.save(str(custom/"own.png"))
    write(custom/"pet.json",dict(spritesheetPath="own.png"))
    owner.setting("pack","paper")
    assert pet.tiles is None and pet.image().width()==192 and pet.image().toImage().pixelColor(60,45)==QColor("#51aa88")
    owner.setting("pack","cartethyia")
    result["configuration"]={"multiline_ctrl_v":unlocked,"immediate_persistence":True,"legacy_false_new_true_preserved":True,"custom_sheet_pixels":True}
    region=QRect(50,60,760,520)
    desk=pet.pos()
    with patch.object(host,"foreground",return_value=(region,False,7)):
        owner.setting("placement","both")
        copy=owner.copy
        p=copy.geometry().center()
        drag(copy,[p,p-QPoint(30,25),p-QPoint(60,50)],.24)
        parked=copy.pos()
        owner.apply_placement()
        assert copy.pos()==parked and pet.pos()==desk and not copy.physics.isActive()
        frac=(owner.config["codexX"],owner.config["codexY"])
        owner.setting("placement","codex")
        assert pet.pos()==parked
        w,h=640,400
        resized=QRect(120,80,w,h)
        with patch.object(host,"foreground",return_value=(resized,False,7)):
            owner.apply_placement()
            assert abs(pet.x()-resized.left()-frac[0]*(w-pet.width()))<1
            assert abs(pet.y()-resized.top()-frac[1]*(h-pet.height()))<1
        owner.apply_placement()
        # Dispatch native-widget mouse gestures; run impact tests at a known incoming normal speed.
        center=pet.geometry().center()
        drag(pet,[center,center+QPoint(-20,-4),center+QPoint(-85,-12)])
        assert pet.physics.isActive() and pet.velocity[0]<0
        pet.physics.stop()
        center=pet.geometry().center()
        drag(pet,[center,center+QPoint(-40,0),center+QPoint(-95,0)],double=True)
        assert pet.physics.isActive() and pet.velocity[0]>0
        pet.physics.stop()
        speeds=[]
        pet.impacted.connect(speeds.append)
        starts=[]
        for dx,dy in ((-1,0),(1,0),(0,-1),(0,1)):
            pet.arena=region
            p=region.center()-pet.rect().center()
            if dx: p.setX(region.x() if dx<0 else region.right()+1-pet.width())
            if dy: p.setY(region.y() if dy<0 else region.bottom()+1-pet.height())
            pet.fx,pet.fy=p.x(),p.y();pet.velocity=[dx*1600,dy*1600];pet.last=time.monotonic()-.015
            pet.fly()
            assert region.contains(pet.geometry()) and (pet.velocity[0]*dx+pet.velocity[1]*dy)<0
            assert pet.action in pet.behavior["impacts"]; starts.append(pet.started)
        assert len(set(starts))==1 and len(speeds)==4
        owner.toggle();assert not pet.isVisible() and not pet.frame.isActive()
        owner.toggle();assert owner.config["placement"]=="codex" and pet.isVisible()
        owner.setting("placement","both")
        pet.play("认真敲动按键");pump(.23);pet.repaint()
        assert owner.copy.pixmap().toImage()==pet.last_image.toImage()
        owner.setting("placement","desktop")
    result["motion"]={"window_slow_park":True,"owner_resize_relative":True,"independent_copy":True,"straight_and_slingshot":True,
                      "four_reflected_normals":len(speeds),"one_impact_animation":True,"off_hotkey_restores":True,"shared_frame":True}
    fixture=read(repo/"tests/fixtures/behavior-0.2.2.json",{})
    for roll,fixed,kind in fixture["rolls"]:
        assert pet.next_pool(roll,.25,fixed)[0]==kind
    for roll,right,group in fixture["categoryRolls"]:
        pet.facing_right=right
        assert pet.next_pool(.99,roll,True)[1]==next(g["actions"] for g in pet.behavior["categories"] if g["group"]==group)
    pet.facing_right=False
    key=pet.pick(pet.behavior["turn"])
    pet.play(key,"turn");assert not pet.facing_right
    pet.until=0;pet.advance();assert pet.facing_right
    assert len(behavior()["cues"])==32
    for action,entry in behavior()["cues"].items():
        pics=eligible_pictures(gallery(owner.folder),Rules(owner.config))
        with patch("dialogue.random.random",return_value=.499):
            pic=scene_picture(action,pics)
            allowed={p["id"] for p in pics}.intersection(entry.get("pictures",[]))
            assert (pic in allowed) if allowed else not pic
        with patch("dialogue.random.random",return_value=.5): assert not scene_picture(action,pics)
    result["behavior"]={"rolls":len(fixture["rolls"]),"category_edges":len(fixture["categoryRolls"]),"deferred_turn_flip":True,"authored_cues":32}
    stage("working",task="甲"*44)
    assert owner.card.mode=="caption" and owner.card.body.text()=="甲"*40+"…" and not owner.card.portrait.isVisible()
    stamp=pet.started
    stage("working",task="下一步");assert pet.started==stamp and owner.card.body.text()=="下一步"
    stage("review");assert pet.stage=="working" and owner.review_timer.isActive()
    pump(5.13);assert pet.stage=="review"
    stage("working");stage("review")
    stage("thinking","other","two");assert pet.stage=="thinking" and not owner.review_timer.isActive()
    stage("waiting-for-approval");prior=pet.action
    pet.until=0;pet.advance(); assert pet.action!=prior and pet.action in pet.behavior["work"]["waiting-for-approval"]["clips"]
    stage("working");pet.gesture("whisper");pet.until=0;pet.advance()
    assert pet.action in pet.behavior["work"]["working"]["clips"]
    stage("success");started=pet.started;stage("idle","","")
    assert pet.state=="idle" and pet.purpose=="terminal" and pet.started==started
    pet.until=0;pet.advance();assert pet.purpose!="terminal"
    stage("working");owner.offer("reply","说句话",3,12);owner.offer("notice","已结束",4,10);owner.offer("todo","待办",5,11)
    assert owner.card.mode=="todo"
    owner.delta(owner.serial,"流式更新")
    assert owner.card.mode=="todo" and owner.card.body.text()=="待办"
    owner.end_notice();assert owner.card.body.text()=="已结束"
    owner.end_notice();assert owner.card.body.text()=="说句话"
    owner.end_notice();assert owner.card.mode=="caption"
    owner.compose();owner.offer("notice","稍后",4,10); assert owner.card.mode=="input"
    owner.card.close_card();stage("idle","","")
    owner.sleep_toggle();assert pet.purpose=="bedtime"
    pet.until=0;pet.advance(); assert pet.purpose=="sleep"
    owner.sleep_toggle();assert pet.purpose=="waking"
    owner.notice_timer.stop();owner.card.close_card()
    result["work"]={"same_turn_delay_s":5,"text_change_kept_phase":True,"new_owner_immediate":True,
                    "approval_rotates":True,"speech_resumes_work":True,"terminal_one_shot":True,"priority_restore":True,
                    "sleep_and_wake":True}

def screens():
    rows=[
      ("composer","input","","没忍住笑出声",0),
      ("plain-reply","reply","你好！😊","隔着屏幕轻声呼唤",0),
      ("illustrated-reply","reply","祝你新年快乐，愿你心如明镜，温暖如初。","擦着桌子和你说话",2),
      ("action-cue","cue","请收下小骑士的敬意。","提裙行骑士礼",0),
      ("work-details","work","执行中\n工具　demo\n耗时　0 秒\n计划　1/2 · 验证","认真敲动按键",0)]
    pet.frame.stop();pet.blend_timer.stop()
    stats={}
    for label,mode,text,clip,tick in rows:
        height=144 if mode=="work" else 168
        pet.setFixedSize(round(height*192/208),height)
        pet.move(pet.bounds().center()-pet.rect().center())
        owner.card_pet=pet
        art=str(ROOT/"src/web/portraits/happy-1.png") if label=="illustrated-reply" else None
        owner.card.display(mode,text,art=art)
        pump(.15)
        pet.play(clip);pet.frame.stop()
        pet.started=time.monotonic()-(tick+.25)/12
        pet.drawn_key=clip;pet.fading=None;pet.blend_timer.stop()
        with patch("pet.time.monotonic",return_value=pet.started+(tick+.25)/12):
            body=pet.grab()
        bubble=owner.card.grab()
        bounds=pet.geometry().united(owner.card.geometry()).adjusted(-8,-8,8,8)
        picture=QImage(bounds.width()*2,bounds.height()*2,QImage.Format_RGB32)
        picture.setDevicePixelRatio(2);picture.fill(QColor(241,243,234))
        p=QPainter(picture);p.setRenderHint(QPainter.SmoothPixmapTransform)
        for w,image in ((pet,body),(owner.card,bubble)):
            p.drawPixmap(w.geometry().translated(-bounds.topLeft()),image)
        p.end()
        assert picture.save(str(args.output/(label+".png")))
        assert abs(pet.geometry().center().x()-owner.card.geometry().center().x())<=1
        stats[label]=dict(card=[owner.card.width(),owner.card.height()],pet=[pet.width(),pet.height()],
                          picture=owner.card.portrait.isVisible(),font=QFontInfo(owner.card.body.font()).family(),dpr=pet.devicePixelRatioF())
    owner.card.display("reply","长回复换行。"*200)
    qt.processEvents()
    assert owner.card.scroll.verticalScrollBar().maximum()>0
    result["screens"]=stats
try:
    if args.screens: screens()
    else: check_world()
    print(json.dumps(result,ensure_ascii=False),flush=True)
    (args.output/"parity.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
finally:
    owner.shutdown()
