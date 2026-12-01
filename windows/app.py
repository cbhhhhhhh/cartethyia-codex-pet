import argparse
import ctypes
import datetime
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import threading
import time
from common import DATA, ROOT, read, write
from PySide6.QtCore import QAbstractNativeEventFilter, QLockFile, QObject, QPoint, QRect, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QCursor, QDesktopServices, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from shiboken6 import isValid
from PySide6.QtWidgets import (QApplication,QDialog,QInputDialog,QLabel,QMenu,QMessageBox,QSystemTrayIcon,
                               QTextEdit,QVBoxLayout,QLineEdit)
import archive
from dialogue import migrate_words, Rules, gallery, cue_line, scene_picture, eligible_pictures, work_caption
from pet_response import answer as generate_answer
from providers import list_models, route
import reminders
from cards import Card, LABELS, PictureMenu, Settings, STYLE, Tasks, button
from core import Work
from model_store import install, PROJECTOR, RUNTIME, VISION
from placement import CompanionCopy, foreground
from pet import FLAGS, Pet, ROWS
from state import VALID_ID, allow_whisper
from transport import name, send
from weather import Weather


class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        self.hwnd=int(owner.pet.winId())
        self.keys=[]
        self.user=ctypes.windll.user32
        self.bind()

    def bind(self):
        self.clear()
        bindings=[(1,3,self.owner.config["shortcut"])]
        if self.owner.profile=="main":
            bindings.extend([(2,7,"M"),(3,7,"Q")])
        for idx,mods,key in bindings:
            if len(key)==1 and self.user.RegisterHotKey(self.hwnd,idx,mods|0x4000,ord(key)):
                self.keys.append(idx)
            elif idx==1:
                self.owner.tray.showMessage("卡提希娅","唤醒快捷键已被占用，可在设置里换键。")

    def clear(self):
        for idx in self.keys:
            self.user.UnregisterHotKey(self.hwnd,idx)
        self.keys.clear()

    def nativeEventFilter(self,event_type,message):
        from ctypes.wintypes import MSG
        msg=MSG.from_address(int(message))
        if msg.message==0x312 and msg.wParam in self.keys:
            action={1:self.owner.toggle,2:self.owner.mute,3:QApplication.quit}[msg.wParam]
            QTimer.singleShot(0,action)
            return True,0
        return False,0


class Companion(QObject):
    stream=Signal(int,str)
    finished=Signal(int,object,str)
    progress=Signal(str)
    modelDone=Signal()
    registered=Signal()
    modelList=Signal(str,object,str)
    def __init__(self,profile,server):
        super().__init__()
        self.profile=profile
        self.folder=DATA/"profiles"/profile
        self.folder.mkdir(parents=True,exist_ok=True)
        self.cfgfile=self.folder/"config.json"
        defaults=read(ROOT/"examples/config.json",{})
        saved = read(self.cfgfile, {})
        migrated = migrate_words(dict(saved))
        if "replyArt" in migrated:
            for key in ("chatImages","whisperImages"):
                migrated.setdefault(key,migrated["replyArt"])
        if saved.get("asleep") and "lastPlacement" not in saved:
            migrated.update(lastPlacement=saved.get("placement","desktop"),placement="off",asleep=False)
        migrated.setdefault("lastPlacement",migrated.get("placement","desktop") if migrated.get("placement")!="off" else "desktop")
        if self.cfgfile.exists() and migrated != saved:
            write(self.cfgfile, migrated)
        self.config={**defaults,"vision":VISION,"projector":PROJECTOR,"backend":"auto",**migrated}
        self.config["mapping"]={**defaults["mapping"],**self.config["mapping"]}
        self.history=archive.normalize(read(self.folder/"history.json",[]))
        self.pet=Pet(self.config)
        self.copy=CompanionCopy(self)
        self.card_pet=self.pet
        self.last_front=None
        self.work_key=None
        self.work_since=0
        self.caption_key=None
        self.caption=""
        self.dismissed=False
        self.held_cards={}
        self.review_timer=QTimer(self,singleShot=True)
        self.review_timer.timeout.connect(lambda:self.present_stage(self.work.last))
        self.pet.rendered.connect(self.copy_frame)
        if not self.cfgfile.exists():
            area=self.pet.bounds()
            self.pet.move(area.right()-self.pet.width()-36,area.bottom()-self.pet.height()-44)
            self.config.update(x=self.pet.x(), y=self.pet.y())
        self.server=server
        self.sockets=set()
        self.server.newConnection.connect(self.connections)
        self.cancel=None
        self.worker=None
        self.serial=0
        self.partial=""
        self.last_action=""
        self.last_thread=""
        self.settings=None
        self.tasks=None
        self.logwindow=None
        self.downloading=False
        self.weather=Weather()
        self.last_whisper=time.monotonic()
        self.card=Card(self)
        self.interaction=read(self.folder/"interaction.json",{})
        self.last_cue=0
        self.next_action=time.monotonic()+random.uniform(25,55)
        self.notices=[]
        self.notice_key=None
        self.usage_key=""
        self.modelList.connect(self.models_loaded)
        for surface in (self.pet,self.copy):
            surface.positioned.connect(self.position_cards)
            surface.settled.connect(lambda s=surface:self.save_position(s))
            surface.clicked.connect(lambda s=surface:self.touch(s))
            surface.menuAt.connect(lambda pos,s=surface:self.surface_menu(s,pos))
            surface.held.connect(lambda s=surface:self.hold(s))
            surface.released.connect(self.release)
            surface.impacted.connect(lambda speed:self.pet.gesture("impacts") if speed>=1200 else None)
        self.tray=QSystemTrayIcon(QApplication.windowIcon(),self)
        self.tray.setToolTip("卡提希娅 · "+profile)
        self.tray.activated.connect(lambda reason:self.open_settings() if reason==QSystemTrayIcon.DoubleClick else None)
        self.traymenu=QMenu()
        self.traymenu.aboutToShow.connect(lambda:self.fill_menu(self.traymenu))
        self.tray.setContextMenu(self.traymenu)
        self.tray.show()
        self.work=Work(self.folder)
        if self.work.audit:
            self.pet.painted.connect(lambda state:self.work.record(dict(painted=state,thread=self.work.last.get("thread",""))))
        self.work.track_cost=bool(self.config["trackCost"])
        self.work.started.connect(self.turn_started)
        self.work.usageChanged.connect(self.refresh_usage)
        self.work.quotaChanged.connect(lambda text:self.card.display("quota",text) if self.card.mode=="quota" else None)
        self.work.changed.connect(self.state)
        self.work.notice.connect(self.notice)
        self.keys=Hotkeys(self)
        QApplication.instance().installNativeEventFilter(self.keys)
        self.stream.connect(self.delta)
        self.finished.connect(self.answer)
        self.progress.connect(lambda text:self.settings.download.setText(text) if self.settings else None)
        self.modelDone.connect(lambda:setattr(self,"downloading",False))
        self.registered.connect(self.open_settings)
        self.tick=QTimer(self,interval=2000)
        self.tick.timeout.connect(self.periodic)
        self.tick.start()
        self.notice_timer=QTimer(self,singleShot=True,interval=5500)
        self.notice_timer.timeout.connect(self.end_notice)
        self.placement_timer=QTimer(self, interval=350)
        self.placement_timer.timeout.connect(self.apply_placement)
        self.apply_placement()
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def hold(self,surface):
        self.pet.held_surface=surface
        self.pet.gesture("drag")

    def release(self):
        self.pet.held_surface=None
        if self.pet.purpose=="drag": self.pet.resume()

    def pet_click(self):
        self.touch(self.pet)

    def touch(self,surface):
        self.card_pet=surface
        if self.config.get("asleep"):
            self.sleep_toggle()
            return
        self.pet.gesture("click")
        self.compose()

    def surface_menu(self,surface,pos):
        self.card_pet=surface
        self.menu(pos)

    def copy_frame(self, frame):
        if self.copy.isVisible():
            self.copy.setPixmap(frame)

    def apply_placement(self):
        mode=self.config.get("placement","desktop")
        watch=mode in ("both","codex") or mode=="desktop" and self.config.get("hideFullscreen")
        if watch and not self.placement_timer.isActive():
            self.placement_timer.start()
        elif not watch:
            self.placement_timer.stop()
        rect,full,self.last_front=foreground(self.last_front) if watch else (None,False,None)
        show=mode!="off" and (rect is not None if mode=="codex" else not (full and self.config.get("hideFullscreen")))
        target=self.pet if mode=="codex" else self.copy
        width=self.config["size"]
        full_size=QSize(width,round(width*208/192))
        fitted=full_size
        if rect is not None and mode in ("both","codex"):
            fitted=full_size.scaled(rect.size(),Qt.KeepAspectRatio) if not (rect.width()>=full_size.width() and rect.height()>=full_size.height()) else full_size
        self.pet.setFixedSize(fitted if mode=="codex" else full_size)
        self.copy.setFixedSize(fitted)
        if mode!="codex": self.pet.host_rect=None
        if rect is not None and mode in ("codex","both") and target.host_rect!=rect:
            previous=target.host_rect
            if previous is not None:
                self.config.update(codexX=max(0,min(1,(target.x()-previous.x())/max(1,previous.width()-target.width()))),
                                   codexY=max(0,min(1,(target.y()-previous.y())/max(1,previous.height()-target.height()))))
            target.host_rect=rect
            dx,dy=max(0,rect.width()-target.width()),max(0,rect.height()-target.height())
            fx=self.config.get("codexX",max(0,dx-12)/max(1,dx))
            fy=self.config.get("codexY",max(0,dy-12)/max(1,dy))
            target.move(rect.x()+round(dx*max(0,min(fx,1))),rect.y()+round(dy*max(0,min(fy,1))))
            if target.physics.isActive():
                target.fx,target.fy=target.x(),target.y()
        if rect is None or mode!="both":
            self.copy.physics.stop()
            self.copy.host_rect=None
        copy_visible=show and rect is not None and mode=="both"
        if copy_visible!=self.copy.isVisible():
            self.copy.setVisible(copy_visible)
            if copy_visible:
                self.pet.update()
            elif self.card_pet is self.copy:
                self.card.close_card()
                self.card_pet=self.pet
        if self.pet.isVisible()!=show:
            self.pet.setVisible(show)
        if show and not self.pet.frame.isActive(): self.pet.frame.start()
        if not show:
            self.pet.frame.stop()
            self.pet.physics.stop()
            if self.card.isVisible(): self.card.close_card()

    def connections(self):
        while self.server.hasPendingConnections():
            sock=self.server.nextPendingConnection()
            self.sockets.add(sock)
            sock.setReadBufferSize(8192)
            sock.readyRead.connect(lambda s=sock:self.receive(s))
            sock.disconnected.connect(lambda s=sock:self.disconnected(s))
            self.receive(sock)

    def disconnected(self,sock):
        self.sockets.discard(sock)
        if isValid(sock):
            self.receive(sock)
            sock.deleteLater()

    def receive(self,sock):
        while sock.canReadLine():
            try:
                msg=json.loads(bytes(sock.readLine(8192)))
                cmd=msg.get("command")
                if cmd=="settings":
                    self.open_settings()
                elif cmd=="quit":
                    QApplication.quit()
                elif msg.get("source")=="hook":
                    self.work.accept(msg)
            except (ValueError,TypeError,AttributeError):
                pass

    def state(self,status):
        self.pet.state=status["state"]
        self.pet.update()
        key=(status.get("thread"),status.get("turn"))
        stage=status.get("presentation",status["state"])
        self.review_timer.stop()
        remaining=5-(time.monotonic()-self.work_since)
        if key==self.work_key and stage=="review" and self.pet.stage=="working" and remaining>0:
            self.review_timer.start(max(1,round(remaining*1000)))
        else:
            self.present_stage(status)
        if self.card.mode=="work": self.work_details()

    def present_stage(self,status):
        stage=status.get("presentation",status.get("state","idle"))
        key=(status.get("thread"),status.get("turn"))
        caption_key=(key,stage,status.get("task") or status.get("tool") or "")
        if caption_key!=self.caption_key:
            self.caption_key=caption_key
            self.caption=work_caption(stage,caption_key[2],self.config)
            self.dismissed=False
        if self.pet.stage!=stage or self.work_key!=key:
            self.work_key=key
            self.work_since=time.monotonic()
            self.pet.stage=stage
            if not self.config.get("asleep") and self.pet.drag is None and self.copy.drag is None:
                if stage!="idle":
                    self.pet.physics.stop()
                    self.copy.physics.stop()
                    self.pet.work_pose()
                elif self.pet.purpose!="terminal":
                    self.pet.resume()
        if stage in ("idle","success","error") and self.card.mode=="caption":
            self.card.close_card()
        else:
            self.show_caption()

    def show_caption(self):
        if (self.caption and self.pet.stage not in ("idle","success","error") and not self.dismissed
                and self.config["notifications"] and not self.config["muted"] and not self.config.get("asleep")
                and self.pet.isVisible() and self.card.mode in ("","caption")):
            self.card.display("caption",self.caption)

    def work_details(self):
        s=self.work.last
        seconds=max(0,int(time.monotonic()-s["since"])) if s.get("since") else 0
        title="执行中" if s.get("state")=="working" else LABELS.get(s.get("state"),"待机")
        self.card.display("work",f"{title}\n工具　{s.get('tool') or '—'}\n耗时　{seconds} 秒\n计划　{s.get('progress') or '—'}")

    def position_cards(self):
        if self.card.isVisible():
            self.card.layout_at_pet()

    def turn_started(self,thread,turn):
        self.notices=[n for n in self.notices if n[1]!=thread or n[2]==turn]
        if self.card.mode=="notice" and self.notice_key and self.notice_key[0]==thread and self.notice_key[1]!=turn:
            self.end_notice()

    def notice(self,kind,thread,turn):
        if not self.config["notifications"] or self.config["muted"]:
            return
        if kind=="waiting-for-approval":
            self.notices=[n for n in self.notices if n[1:3]!=(thread,turn)]
        else:
            self.notices=[n for n in self.notices if n[:3]!=("waiting-for-approval",thread,turn)]
        self.notices.append((kind,thread,turn,time.monotonic()+30))
        self.present_notice()

    def end_notice(self):
        if (getattr(self,"voice_active",False) or time.monotonic()-getattr(self,"voice_finished",0)<1.5) and time.monotonic()<getattr(self,"voice_deadline",0):
            self.notice_timer.start(1500)
            return
        if self.card.mode in ("notice","todo","reply","cue","dream"):
            self.card.close_card()
        self.notice_key=None
        self.displayed=None
        self.restore_card()

    def present_notice(self):
        if self.card.mode in ("input","work","usage","quota","todo") or self.config["muted"] or self.config.get("asleep"):
            return
        if self.card.mode=="notice" and getattr(self,"displayed",None) and self.displayed[2]>=4:
            return
        texts={"success":"任务完成了。","error":"这次任务遇到了问题。","waiting-for-approval":"Codex 正在等待你的审批。","timeout":"暂时没有新的工作信号。"}
        while self.notices:
            kind,thread,turn,expires=self.notices.pop(0)
            if time.monotonic()>expires or self.work.active.get(thread)!=turn:
                continue
            if kind=="waiting-for-approval" and (thread,turn) in self.work.reducer.closed:
                continue
            self.notice_key=(thread,turn)
            other=any(t.thread!=thread and not t.terminal for t in self.work.reducer.turns.values())
            line=work_caption(kind,"",self.config) or texts[kind]
            if other: line=f"会话 {thread[:8]} · "+line
            self.notify(line,thread,"voiceNotice",priority=4)
            self.work.record(dict(bubble=kind,thread=thread,turn=turn))
            break

    def offer(self,mode,text,priority,seconds,emotion="calm",art=None,thread=""):
        if not self.pet.isVisible() or self.card.mode in ("input","work","usage","quota"):
            return False
        now=time.monotonic()
        record=(mode,text,priority,now+seconds,emotion,art,thread)
        current=getattr(self,"displayed",None)
        if current and self.card.mode==current[0] and now<current[3]:
            if current[2]>priority:
                self.held_cards[priority]=record
                return False
            if priority>current[2]:
                self.held_cards[current[2]]=current
        self.displayed=record
        self.last_thread=thread
        self.card.display(mode,text,emotion,art=art)
        self.notice_timer.start(max(1,round(seconds*1000)))
        self.voice_deadline=now+50
        return True

    def restore_card(self):
        if self.card.mode or not self.pet.isVisible() or self.config.get("asleep"):
            return
        self.present_notice()
        if self.card.mode: return
        for priority in sorted(self.held_cards,reverse=True):
            mode,text,_,expires,emotion,art,thread=self.held_cards.pop(priority)
            remaining=expires-time.monotonic()
            if remaining>0:
                self.offer(mode,text,priority,remaining,emotion,art,thread)
                return
        self.show_caption()

    def notify(self,text,thread,voice,priority=0):
        if self.config["muted"] or self.config.get("asleep"): return
        priority=priority or (5 if voice=="voiceTodo" else 2)
        shown=self.offer("todo" if priority==5 else "notice",text,priority,10,thread=thread or "")
        if not shown and not self.pet.isVisible():
            self.tray.showMessage("卡提希娅",text)
        if shown and self.config.get(voice): self.speak(text)

    def speak(self,text):
        if self.config["muted"] or not Rules(self.config).allows(text):
            return
        script="[Console]::InputEncoding=[Text.Encoding]::UTF8; $v=New-Object -ComObject SAPI.SpVoice; [void]$v.Speak([Console]::In.ReadToEnd(),16)"
        voice_id=self.voice_id=getattr(self,"voice_id",0)+1
        self.voice_active=True
        def run():
            try:
                subprocess.run(["powershell.exe","-NoProfile","-Command",script],input=text.encode(),creationflags=subprocess.CREATE_NO_WINDOW,timeout=90)
            except (OSError,subprocess.TimeoutExpired):
                logging.exception("Windows speech service")
            finally:
                if self.voice_id==voice_id:
                    self.voice_active=False
                    self.voice_finished=time.monotonic()
        threading.Thread(target=run,daemon=True).start()

    def periodic(self):
        if self.profile=="main" and not self.config["muted"] and self.pet.isVisible() and self.card.mode in ("","caption") and not self.config.get("asleep"):
            warning = self.work.ledger.budget_alert(self.config.get("budgetUsd"), acknowledge=False)
            if warning:
                self.pet.play("waving")
                self.notify(warning,"","voiceNotice")
                if self.card.isVisible():
                    self.work.ledger.ack_budget(datetime.date.today().isoformat())
        self.present_notice()
        if self.card.mode=="work":
            self.work_details()
        for item in reminders.pending(DATA if self.profile=="main" else self.folder):
            self.notify(item["text"],item["thread"],"voiceTodo")
        cfg=self.config
        if allow_whisper(time.monotonic(),self.last_whisper,cfg["minutes"],datetime.datetime.now().hour,cfg["quietStart"],cfg["quietEnd"],
                         cfg["whispers"],cfg["muted"],cfg["focus"] or not self.pet.isVisible() or self.card.mode not in ("","caption") or self.cancel is not None or (cfg.get("asleep") and not cfg["dreams"])):
            self.last_whisper=time.monotonic()
            source,model=route(cfg,True)
            if source!="local" or (RUNTIME/model).is_file():
                self.chat("",None,True,mode="dream" if cfg.get("asleep") else "whisper")
            else:
                self.notify(Rules(cfg).safe_line(), None, "voiceWhisper")
        if not self.card.mode: self.restore_card()

    def compose(self):
        if self.config.get("chat") and not self.config.get("asleep"):
            self.card.compose()

    def chat(self,prompt,image,whisper=False,picture="",mode=""):
        self.cancel_chat(visible=False)
        self.serial+=1
        ident=self.serial
        cancel=self.cancel=threading.Event()
        cfg=dict(self.config,_workStage=self.pet.stage)
        self.chat_mode=mode
        history=archive.context(self.history,cfg["rounds"])
        previous=dict(self.interaction)
        self.pending=(prompt,image,whisper,picture)
        self.partial=""
        if not whisper:
            self.notice_timer.stop()
            self.card.display("stream","正在思考…","focused")
        def run():
            try:
                rules=Rules(cfg)
                weather=self.weather.current(cfg["weatherCity"]) if cfg["weatherEnabled"] and not (rules.weather or rules.places) else ""
                result=generate_answer(DATA,self.folder,cfg,history,prompt,whisper,mode,image,picture,
                    previous.get("clip",""),previous.get("picture",""),cancel,lambda text:self.stream.emit(ident,text),
                    retrieved_weather=weather,last_kind=previous.get("kind",""),recent_picture=previous.get("recent",""),
                    audit=lambda phase,source,tokens:self.work.petMeter.emit(phase,("碎碎念" if whisper else "聊天")+" · "+source,tokens))
                self.finished.emit(ident,result,"")
            except Exception as exc:
                self.finished.emit(ident,None,str(exc))
        self.worker=threading.Thread(target=run,daemon=True)
        self.worker.start()

    def delta(self,ident,text):
        if ident==self.serial and Rules(self.config).allows(text):
            self.partial=text
            if self.card.mode=="stream" and self.card.isVisible():
                self.card.display("stream",text,"focused",False)

    def answer(self,ident,result,error):
        if ident!=self.serial:
            return
        self.cancel=None
        if not result:
            if error:
                message=error+"。可在设置的模型线路中检查连接。"
                self.card.display("reply",message if Rules(self.config).allows(message) else "模型连接暂时不可用。","sad")
            return
        prompt,image,whisper,forced=self.pending
        rules=Rules(self.config)
        if not rules.allows(result["text"]):
            result.update(text=rules.safe_line(),action="idle",emotion="calm")
        picture=result.get("picture","")
        clip=result.get("clip","")
        if not whisper:
            record=dict(user=prompt,assistant=result["text"],emotion=result["emotion"],action=result["action"],
                        clip=clip,picture=picture,time=time.time())
            if image:
                record["image"]=archive.keep_image(self.folder,image)
            self.history.extend(archive.normalize([record]))
            self.save_history()
        dream=self.chat_mode=="dream"
        if not dream:
            if clip: self.perform(clip,False)
            else:
                action=self.pet.pick(self.pet.behavior.get("whisper"),self.pet.action) or result["action"]
                self.pet.play(action,"speech")
        if picture:
            self.interaction.update(picture=picture,kind="picture")
        self.interaction["recent"]=picture
        write(self.folder/"interaction.json",self.interaction)
        if not result["text"] and clip:
            if self.card.mode=="stream": self.card.close_card()
        elif self.card.mode=="stream" or whisper or self.card.isVisible():
            shown=self.offer("dream" if dream else "reply",result["text"],3,7 if whisper else 12,
                             result["emotion"],next(iter(result.get("art",[])),None))
            if shown and not dream and self.config.get("voiceWhisper" if whisper else "voiceChat"):
                self.speak(result["text"])

    def perform(self,title,with_cue=True):
        self.pet.play(title)
        self.interaction.update(clip=title,kind="action")
        write(self.folder/"interaction.json",self.interaction)
        started=self.pet.started
        def cue():
            if self.pet.started!=started or self.config["muted"] or self.card.mode not in ("","cue","caption") or self.pet.state!="idle" or self.config.get("asleep"):
                return
            rules=Rules(self.config)
            pack=self.config["pack"]
            line=cue_line(title,rules,pack)
            if line and time.monotonic()-self.last_cue>=6:
                self.last_cue=time.monotonic()
                pics=gallery(self.folder,pack)
                art=scene_picture(title,eligible_pictures(pics,rules),pack) if self.config.get("whisperImages") else ""
                self.offer("cue",line,3,3,art=pics.get(art,{}).get("file"))
                if self.config.get("voiceWhisper"):
                    self.speak(line)

        if with_cue:
            QTimer.singleShot(660,cue)

    def cancel_chat(self,visible=True):
        if self.cancel is not None:
            self.cancel.set()
            self.cancel=None
            self.serial+=1
            if visible:
                self.card.display("reply","已中断。")

    def save_history(self):
        write(self.folder/"history.json",self.history)
        write(self.folder/"memory.json",archive.context(self.history,self.config["rounds"]))
        if self.logwindow:
            self.history_text.setPlainText("\n\n".join("我　"+r["user"]+"\n卡提　"+r["assistant"] for r in self.history))

    def history_window(self):
        if not self.logwindow:
            self.logwindow=QDialog()
            self.logwindow.setWindowTitle("卡提希娅 · 聊天记录")
            self.logwindow.resize(460,440)
            box=QVBoxLayout(self.logwindow)
            self.history_text=QTextEdit(readOnly=True)
            box.addWidget(self.history_text)
            box.addWidget(button("清空聊天与记忆",self.clear))
        self.save_history()
        self.logwindow.show()
        self.logwindow.raise_()

    def clear(self):
        if QMessageBox.question(self.logwindow,"清空聊天","清空当前档案的聊天、图片和记忆？")==QMessageBox.Yes:
            self.cancel_chat(False)
            self.card.close_card()
            for item in self.history:
                p=Path(item.get("image","")).resolve()
                if p.parent==(self.folder/"images").resolve():
                    p.unlink(missing_ok=True)
            self.history=[]
            self.interaction={}
            write(self.folder/"interaction.json",{})
            self.save_history()

    def menu(self,pos):
        menu=QMenu()
        self.fill_menu(menu)
        menu.exec(pos)

    def fill_menu(self,menu):
        menu.clear()
        actions=menu.addMenu("点播动作")
        for r in ROWS:
            actions.addAction(r,lambda checked=False,r=r:self.pet.play(r))
        groups={}
        for key,spec in self.pet.clips.items():
            group=spec.get("group","角色包")
            if group not in groups:
                groups[group]=actions.addMenu(group)
            groups[group].addAction(key,lambda checked=False,k=key:self.perform(k))
        pictures = PictureMenu(menu)
        menu.addMenu(pictures)
        for pic in gallery(self.folder,self.config["pack"]).values():
            action = pictures.addAction(QIcon(pic["file"]), pic["title"],
                lambda checked=False,k=pic["id"]:self.chat("",None,True,picture=k))
            action.setData(pic["file"])
        for title,fn in [("工作详情",self.work_details),("当前任务用量",self.show_usage),("待办事项",self.todos),("聊天记录",self.history_window),("账户额度",self.show_quota),("设置",self.open_settings)]:
            menu.addAction(title,fn)
        menu.addSeparator()
        for title,fn in [("叫醒卡提" if self.config.get("asleep") else "睡觉",self.sleep_toggle),("收起" if self.config.get("placement")!="off" else "唤醒",self.toggle),("取消静音" if self.config["muted"] else "静音",self.mute),("退出",QApplication.quit)]:
            menu.addAction(title,fn)

    def jump(self,thread):
        if thread and VALID_ID.fullmatch(thread):
            QDesktopServices.openUrl(QUrl("codex://threads/"+thread))

    def show_quota(self):
        self.card.display("quota",self.work.quota or "正在读取 Codex 账户额度…")
        self.work.official("quota")

    def show_usage(self):
        self.card.display("usage","")
        self.refresh_usage()
        if self.usage_key:
            self.work.official("billing",self.usage_key.split("/")[0])

    def usage_selection(self,key):
        if key:
            self.usage_key=key
            self.refresh_usage()

    def refresh_usage(self):
        if self.card.mode!="usage":
            return
        view=self.work.ledger.view(self.usage_key,explicit_missing=True)
        self.usage_key=view["selected"]
        field=self.card.turns
        field.blockSignals(True)
        field.clear()
        for opt in view["options"]:
            field.addItem(opt["label"],opt["key"])
        field.setCurrentIndex(field.findData(self.usage_key))
        field.blockSignals(False)
        self.card.display("usage",view["text"])

    def test_route(self,whisper):
        cfg=dict(self.config)
        source,model=route(cfg,whisper)
        self.settings.model_status.setText("正在检查连接…")
        def run():
            try:
                if source=="local":
                    models=[p.name for p in RUNTIME.glob("*.gguf") if not p.name.startswith("mmproj")]
                    if model not in models or not any(RUNTIME.glob("llama-*/llama-server.exe")):
                        raise ValueError("请下载或选择已安装的本地模型")
                else:
                    models=list_models(source,cfg)
                    if model and model not in models:
                        raise ValueError("已连接，所选模型不在返回的列表中")
                self.modelList.emit(source,models,"已连接。可用模型 "+str(len(models))+" 个。")
            except Exception as exc:
                self.modelList.emit(source,[],str(exc))
        threading.Thread(target=run,daemon=True).start()

    def models_loaded(self,source,models,message):
        if not self.settings:
            return
        self.settings.model_status.setText(message)
        keys={"api":("apiModel","whisperApiModel"),"codex":("codexModel","whisperCodexModel"),"local":("whisperModel",)}
        for key in keys[source]:
            field=self.settings.model_fields[key]
            field.blockSignals(True)
            for model in models:
                if field.findText(model)<0:
                    field.addItem(model)
            field.blockSignals(False)

    def edit_credential(self):
        from urllib.parse import urlsplit
        from providers import endpoint
        from win_credentials import save_key
        try:
            conn,_,_=endpoint(self.config)
            conn.close()
            u=urlsplit(self.config["apiURL"])
            origin=u.scheme+"://"+u.netloc
            secret,ok=QInputDialog.getText(self.settings,"Windows 凭据管理器",origin+" 的 API 密钥（留空移除）",QLineEdit.Password)
            if ok:
                save_key(origin,secret)
                self.settings.model_status.setText("已更新此服务的 Windows 凭据。")
        except (OSError,ValueError) as exc:
            self.settings.model_status.setText(str(exc))

    def todos(self):
        if not self.tasks:
            self.tasks=Tasks(self)
        self.tasks.refresh()
        self.tasks.show()
        self.tasks.raise_()

    def open_settings(self):
        if self.settings is None:
            self.settings=Settings(self)
        self.settings.show_front()

    def register(self):
        import service
        def run():
            try:
                service.lifecycle()
                write(DATA/"connection.json",{"ok":True})
            except Exception as exc:
                write(DATA/"connection.json",{"ok":False,"message":str(exc)})
            self.registered.emit()
        threading.Thread(target=run,daemon=True).start()

    def download(self,vision):
        if self.downloading:
            return
        self.downloading=True
        def run():
            try:
                install(vision,self.config["backend"],self.progress.emit)
            except Exception as exc:
                self.progress.emit("下载失败，可重试。"+str(exc))
            finally:
                self.modelDone.emit()
        threading.Thread(target=run,daemon=True).start()

    def setting(self,key,value):
        previous = self.config.get(key)
        if key=="placement" and previous!=value:
            if previous in ("desktop","both"):
                self.config.update(x=self.pet.x(),y=self.pet.y())
            if value=="off" and previous!="off":
                self.config["lastPlacement"]=previous
            elif value!="off":
                self.config["lastPlacement"]=value
            self.pet.physics.stop()
            self.copy.physics.stop()
            self.pet.host_rect=self.copy.host_rect=None
            if value in ("desktop","both"):
                self.pet.move(self.config["x"],self.config["y"])
                self.pet.constrain()
        self.config[key]=value
        if key in ("placement","hideFullscreen"):
            if key=="placement" and value=="off":
                self.notices.clear()
                self.held_cards.clear()
                self.notice_timer.stop()
                self.displayed=None
            self.apply_placement()
        write(self.cfgfile,self.config)
        if key=="trackCost":
            self.work.track_cost=bool(value)
        if key in ("persona","blockedWords","avoidWeather","avoidPlaces") and self.cancel:
            self.cancel_chat()
        if key=="size":
            self.pet.set_size(value)
            self.pet.host_rect=self.copy.host_rect=None
            self.apply_placement()
            self.pet.constrain()
        elif key=="pack":
            self.pet.load_pack()
            self.pet.update()
        elif key=="shortcut":
            self.keys.bind()
        elif key=="rounds":
            self.save_history()

    def mapping(self,key,value):
        self.config["mapping"][key]=value
        if key==self.pet.stage and not self.config.get("asleep"):
            self.pet.resume(False)
        write(self.cfgfile,self.config)
        self.pet.update()

    def save_position(self,surface=None):
        surface=surface or self.pet
        if surface.host_rect is not None:
            r=surface.host_rect
            self.config.update(codexX=max(0,min(1,(surface.x()-r.x())/max(1,r.width()-surface.width()))),
                               codexY=max(0,min(1,(surface.y()-r.y())/max(1,r.height()-surface.height()))))
        elif surface is self.pet and self.config.get("placement") in ("desktop","both"):
            self.config.update(x=surface.x(),y=surface.y())
        write(self.cfgfile,self.config)

    def recover(self):
        if self.config.get("placement")=="off": self.toggle()
        area=self.pet.bounds(QCursor.pos())
        self.pet.move(area.center()-self.pet.rect().center())
        self.save_position()

    def toggle(self):
        self.setting("placement",self.config.get("lastPlacement","desktop") if self.config.get("placement")=="off" else "off")

    def sleep_toggle(self):
        sleeping=not self.config.get("asleep")
        self.setting("asleep",sleeping)
        self.cancel_chat(False)
        self.card.close_card()
        key=self.pet.pick(self.pet.library.get("bedtime" if sleeping else "waking"))
        if key: self.pet.play(key,"bedtime" if sleeping else "waking")
        else: self.pet.resume()

    def mute(self):
        self.setting("muted",not self.config["muted"])

    def new_profile(self):
        key,ok=QInputDialog.getText(self.settings,"独立档案","档案名（1–32 个字母、数字、汉字、下划线或短横线）")
        if ok and re.fullmatch(r"[\w-]{1,32}",key):
            subprocess.Popen([sys.executable,str(Path(__file__)),"--profile",key],creationflags=subprocess.CREATE_NO_WINDOW)

    def shutdown(self):
        self.server.newConnection.disconnect(self.connections)
        for sock in list(self.sockets):
            if isValid(sock):
                sock.blockSignals(True)
                sock.close()
        self.sockets.clear()
        self.keys.clear()
        self.cancel_chat(False)
        if self.worker and self.worker.is_alive():
            self.worker.join(2)
        self.save_position()
        self.tray.hide()
        self.work.close()
        self.server.close()
        write(self.folder/"status.json",{"state":"idle","online":False})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--profile",default="main",type=lambda x:x if re.fullmatch(r"[\w-]{1,32}",x) else "main")
    parser.add_argument("--background",action="store_true")
    args=parser.parse_args()
    if send(args.profile,{"command":"settings"}):
        return
    DATA.mkdir(parents=True,exist_ok=True)
    handler=RotatingFileHandler(DATA/"windows.log",maxBytes=256000,backupCount=2,encoding="utf8")
    logging.basicConfig(handlers=[handler],level=logging.ERROR)
    sys.excepthook=lambda typ,value,tb:logging.error("GUI exception",exc_info=(typ,value,tb))
    app=QApplication(sys.argv)
    app.setApplicationName("Cartethyia")
    app.setApplicationVersion("0.2.2")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(str(ROOT/"art/cartethyia.ico")))
    app.setStyleSheet(STYLE)
    lock=QLockFile(str(DATA/("instance-"+args.profile+".lock")))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        for attempt in range(15):
            if send(args.profile,{"command":"settings"}):
                break
            time.sleep(.08)
        return
    server=QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)
    if not server.listen(name(args.profile)):
        send(args.profile,{"command":"settings"})
        return
    owner=Companion(args.profile,server)
    if not args.background:
        owner.open_settings()
    try:
        return app.exec()
    finally:
        lock.unlock()


if __name__=="__main__":
    main()

