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
from PySide6.QtGui import QFontDatabase, QPixmap, QAction, QCursor, QDesktopServices, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from shiboken6 import isValid
from PySide6.QtWidgets import (QApplication,QDialog,QInputDialog,QLabel,QMenu,QMessageBox,QSystemTrayIcon,
                               QTextEdit,QVBoxLayout,QLineEdit)
import archive
from dialogue import migrate_words, Rules, gallery, cue_line, scene_picture, eligible_pictures, work_caption
from pet_response import answer as generate_answer
from providers import list_models, route
import reminders
from cards import Card, LABELS, PictureMenu, STYLE, Tasks, button
from core import Work
from broker_client import BrokerClient
import characters
import roles
import speech
from settings import Settings
from library import CharacterLibrary, Onboarding
from placement import CompanionCopy, foreground
from pet import FLAGS, Pet, ROWS
from state import VALID_ID, allow_whisper
from transport import name, send
from weather import Weather
from webstage import WebStage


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
    registrationDone=Signal(bool)
    weatherReady=Signal(int,str,str)
    def __init__(self,profile,server):
        super().__init__()
        self.profile=profile
        self.folder=DATA/"profiles"/profile
        self.folder.mkdir(parents=True,exist_ok=True)
        self.cfgfile=self.folder/"config.json"
        self.existing_profile = self.cfgfile.exists()
        from win_jobs import Jobs
        self.jobs = Jobs(self)
        self.config = roles.load_profile(self.cfgfile)
        key = self.config["pack"]
        self.character = roles.info(key)
        self.role_folder = characters.profile_folder(self.folder, key, self.config["legacyHistoryRole"])
        self.history = archive.normalize(read(self.role_folder/"history.json", []))
        self.library = self.wizard = None
        self.speech_cancel = threading.Event()
        self.pet=Pet(self.config)
        if self.config.get('pendingPackRestore'):
            self.jobs.message="暂用卡提，原有资料已保留。请在角色库检查所选角色的资源。"
        elif any(str(v).startswith('clip:') and v[5:] not in self.pet.clips for v in self.config['mapping'].values()):
            self.jobs.message="部分旧动作已使用默认映射，请在设置的「动作」中检查。"
        self.pet.setWindowTitle(self.character["nameEN"])
        self.copy=CompanionCopy(self)
        self.copy.setWindowTitle(self.character["nameEN"]+" · Codex")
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
            write(self.cfgfile,self.config)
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
        self.weather=Weather()
        self.last_whisper=time.monotonic()
        self.card=Card(self)
        self.interaction=read(self.role_folder/"interaction.json",{})
        self.last_cue=0
        self.next_action=time.monotonic()+random.uniform(25,55)
        self.notices=[]
        self.notice_key=None
        self.usage_key=""
        for surface in (self.pet,self.copy):
            surface.positioned.connect(self.position_cards)
            surface.settled.connect(lambda s=surface:self.save_position(s))
            surface.clicked.connect(lambda s=surface:self.touch(s))
            surface.menuAt.connect(lambda pos,s=surface:self.surface_menu(s,pos))
            surface.held.connect(lambda s=surface:self.hold(s))
            surface.released.connect(self.release)
            surface.impacted.connect(lambda speed:self.pet.gesture("impacts") if speed>=1200 else None)
        self.tray=QSystemTrayIcon(QApplication.windowIcon(),self)
        self.tray.setToolTip(self.character["name"]+" · "+profile)
        self.tray.activated.connect(lambda reason:self.open_settings() if reason==QSystemTrayIcon.DoubleClick else None)
        self.traymenu=QMenu()
        self.traymenu.aboutToShow.connect(lambda:self.fill_menu(self.traymenu))
        self.tray.setContextMenu(self.traymenu)
        self.tray.show()
        self.work=Work(self.folder, broker=True)
        self.broker=BrokerClient(profile,self.work)
        if self.work.audit:
            self.pet.painted.connect(lambda state:self.work.record(dict(painted=state,thread=self.work.last.get("thread",""))))
        self.work.track_cost=bool(self.config["trackCost"])
        self.work.started.connect(self.turn_started)
        self.work.usageChanged.connect(self.refresh_usage)
        self.work.quotaChanged.connect(self.quota_changed)
        self.quota_band=None
        self.work.changed.connect(self.state)
        self.work.notice.connect(self.notice)
        self.keys=Hotkeys(self)
        QApplication.instance().installNativeEventFilter(self.keys)
        self.stream.connect(self.delta)
        self.finished.connect(self.answer)
        self.registrationDone.connect(self.registration_finished)
        self.weatherReady.connect(self.weather_ready)
        self.web=WebStage(self)
        self.pet.filmError.connect(lambda message:self.offer("notice",message,2,9))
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
        if self.config.get("chat") or self.config.get("pendingProviderChoice"):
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
        height=self.config["size"]
        full_size=QSize(round(height*192/208),height)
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
                    send(self.profile,msg,events=True)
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
        if self.config.get("systemNotifications"):
            self.tray.showMessage(self.character["name"],text)
        if self.config.get("sound"):
            QApplication.beep()
        if shown and self.config.get(voice): self.speak(text)

    def speak(self,text):
        if self.config["muted"] or not Rules(self.config).allows(text):
            return
        self.speech_cancel.set()
        speech_cancel=self.speech_cancel=threading.Event()
        voice,volume=self.config.get("voiceName",""),self.config.get("volume",.45)
        voice_id=self.voice_id=getattr(self,"voice_id",0)+1
        self.voice_active=True
        def run():
            try:
                speech.speak(text,voice,volume,speech_cancel)
            except (OSError,subprocess.SubprocessError):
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
        hold=os.getenv("PET_PLUS_MANUAL_CHAT_ONLY")
        manual=hold and (hold=="1" or Path(hold).is_file())
        if not manual and allow_whisper(time.monotonic(),self.last_whisper,cfg["minutes"],datetime.datetime.now().hour,cfg["quietStart"],cfg["quietEnd"],
                         cfg["whispers"],cfg["muted"],cfg["focus"] or not self.pet.isVisible() or self.card.mode not in ("","caption") or self.cancel is not None or (cfg.get("asleep") and not cfg["dreams"])):
            self.last_whisper=time.monotonic()
            self.chat("",None,True,mode="dream" if cfg.get("asleep") else "whisper")
        if not self.card.mode: self.restore_card()

    def compose(self):
        if self.config.get("asleep"):
            return
        if self.config["chatSource"]=="off":
            self.open_settings(3)
        else:
            if self.config.get("placement")=="off": self.toggle()
            self.card.compose()

    def manual_weather(self):
        cfg=self.config
        rules=Rules(cfg)
        if not cfg["weatherEnabled"] or rules.weather or rules.places:
            self.offer("notice","当前设置已限制此话题。",2,5)
            return
        city=cfg.get("weatherCity","").strip()
        if not city:
            self.open_settings(4)
            return
        generation=self.card.generation
        def fetch():
            self.weatherReady.emit(generation,city,self.weather.current(city))
        threading.Thread(target=fetch,daemon=True).start()

    def weather_ready(self,generation,city,reply):
        if (generation==self.card.generation and self.config["weatherEnabled"]
                and city==self.config.get("weatherCity","").strip() and Rules(self.config).allows(reply)):
            self.offer("notice",reply or "暂时没有查询结果。",2,9)


    def chat(self,prompt,image,whisper=False,picture="",mode=""):
        try:
            route(self.config,whisper)
        except ValueError:
            if mode not in ("whisper","dream"):
                self.open_settings(3)
            return
        folder=self.role_folder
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
                weather=self.weather.current(cfg["weatherCity"]) if cfg["weatherEnabled"] and not whisper and re.search(r"天气|气温|降雨|下雨|weather|forecast",prompt,re.I) and not (rules.weather or rules.places) else ""
                result=generate_answer(DATA,folder,cfg,history,prompt,whisper,mode,image,picture,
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
                if self.chat_mode not in ("whisper","dream"):
                    from preference import codex_error
                    message=codex_error({"message":error}) if not Rules(self.config).allows(error) else error
                    if not Rules(self.config).allows(message):
                        message="本次回复未能送达，请在模型页测试连接。"
                    self.offer("reply",message,3,8,"sad")
                elif self.card.mode=="stream":
                    self.card.close_card()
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
                record["image"]=archive.keep_image(self.role_folder,image)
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
        write(self.role_folder/"interaction.json",self.interaction)
        if not result["text"] and clip:
            if self.card.mode=="stream": self.card.close_card()
        elif self.card.mode=="stream" or whisper or self.card.isVisible():
            shown=self.offer("dream" if dream else "reply",result["text"],3,7 if whisper else 12,
                             result["emotion"],next(iter(result.get("art",[])),None))
            if shown and not dream and self.config.get("voiceWhisper" if whisper and self.chat_mode in ("whisper","dream") else "voiceChat"):
                self.speak(result["text"])

    def perform(self,title,with_cue=True):
        self.pet.play(title)
        recent=[title]+[k for k in self.interaction.get("recentPerformances",[]) if k!=title]
        self.interaction.update(clip=title,kind="action",recentPerformances=recent[:3])
        write(self.role_folder/"interaction.json",self.interaction)
        started=self.pet.started
        def cue():
            if self.pet.started!=started or self.config["muted"] or self.card.mode not in ("","cue","caption") or self.pet.state!="idle" or self.config.get("asleep"):
                return
            rules=Rules(self.config)
            pack=self.config["pack"]
            line=cue_line(title,rules,pack)
            if line and time.monotonic()-self.last_cue>=6:
                self.last_cue=time.monotonic()
                pics=gallery(self.role_folder,pack)
                art=scene_picture(title,eligible_pictures(pics,rules),pack) if self.config.get("chatImages") else ""
                self.offer("cue",line,3,3,art=pics.get(art,{}).get("file"))
                if self.config.get("voiceWhisper"):
                    self.speak(line)

        if with_cue:
            if self.pet.film:
                requested=self.pet.film.timeline.wanted.key
                ident=self.pet.clips[requested]["film"]["id"]
                def entry(key,n):
                    if self.pet.started!=started or key==ident and n==0:
                        self.pet.filmFrame.disconnect(entry)
                        if self.pet.started==started:QTimer.singleShot(660,cue)
                self.pet.filmFrame.connect(entry)
            else:QTimer.singleShot(660,cue)

    def cancel_chat(self,visible=True):
        if self.cancel is not None:
            self.cancel.set()
            self.cancel=None
            self.serial+=1
            if visible:
                self.card.display("reply","已中断。")

    def save_history(self):
        write(self.role_folder/"history.json",self.history)
        write(self.role_folder/"memory.json",archive.context(self.history,self.config["rounds"]))
        if self.logwindow:
            self.history_text.setPlainText("\n\n".join("我　"+r["user"]+"\n"+self.character["shortName"]+"　"+r["assistant"] for r in self.history))

    def history_window(self):
        if not self.logwindow:
            self.logwindow=QDialog()
            self.logwindow.setWindowTitle(self.character["name"]+" · 聊天记录")
            self.logwindow.resize(460,440)
            box=QVBoxLayout(self.logwindow)
            self.history_text=QTextEdit(readOnly=True)
            box.addWidget(self.history_text)
            box.addWidget(button("清空聊天与记忆",self.clear))
        self.save_history()
        self.logwindow.show()
        self.logwindow.raise_()

    def clear(self):
        if QMessageBox.question(self.logwindow,"清空聊天","清空"+self.character["name"]+"在当前档案的聊天、图片和记忆？")==QMessageBox.Yes:
            self.cancel_chat(False)
            self.card.close_card()
            for item in self.history:
                p=Path(item.get("image","")).resolve()
                if p.parent==(self.role_folder/"images").resolve():
                    p.unlink(missing_ok=True)
            self.history=[]
            self.interaction={}
            write(self.role_folder/"interaction.json",{})
            self.save_history()

    def menu(self,pos):
        menu=QMenu()
        self.fill_menu(menu)
        menu.exec(pos)

    def fill_menu(self,menu):
        menu.clear()
        asleep=bool(self.config.get("asleep"))
        menu.addAction("和"+self.character["shortName"]+"说话" if self.config.get("chat") and self.config["chatSource"]!="off" else "选择聊天方式…",self.compose).setEnabled(not asleep)
        whisper=menu.addAction("说句碎碎念",lambda:self.chat("",None,True,mode="manual"))
        try:route(self.config,True);whisper.setEnabled(not asleep)
        except ValueError:whisper.setEnabled(False)
        menu.addAction("聊天记录",self.history_window)
        menu.addSeparator()
        actions=menu.addMenu("点播动作");actions.setEnabled(not asleep)
        playable=sorted(k for k,s in self.pet.clips.items() if not s.get("system"))
        def entry(sub,k):
            poster=self.pet.clips[k].get("poster")
            icon=QIcon(str(self.pet.cliproot/poster)) if poster else QIcon()
            sub.addAction(icon,k,lambda checked=False,key=k:self.perform(key))
        if playable:
            actions.addAction("随机表演",lambda:self.perform(random.choice(playable)))
            recent=[k for k in self.interaction.get("recentPerformances",[]) if k in playable][:3]
            if recent:
                section=actions.addMenu("最近点播")
                for k in recent:entry(section,k)
            actions.addSeparator()
            groups={}
            for k in playable:
                group=self.pet.clips[k].get("group","")
                if len(playable)>16 and group and group not in groups:groups[group]=actions.addMenu(group)
                entry(groups.get(group,actions),k)
            actions.addSeparator();actions.addAction("预览全部动作…",self.open_library)
        else:
            for r in ROWS:actions.addAction(r,lambda checked=False,r=r:self.pet.play(r))
        pictures=PictureMenu(menu);menu.addMenu(pictures)
        pictures.addAction("可用于对话或碎碎念" if self.config.get("chatImages") or self.config.get("whisperImages") else "手动点选配图").setEnabled(False)
        for pic in gallery(self.role_folder,self.config["pack"]).values():
            action=pictures.addAction(QIcon(pic["file"]),pic["title"],lambda checked=False,k=pic["id"]:self.chat("",None,True,picture=k))
            action.setData(pic["file"])
        menu.addAction("叫醒"+self.character["shortName"] if asleep else "睡觉",self.sleep_toggle)
        menu.addAction("角色库…",self.open_library)
        menu.addSeparator()
        menu.addAction("待办事项",self.todos).setEnabled(not asleep)
        work=menu.addMenu("工作信息")
        for title,fn in (("工作详情",self.work_details),("账户额度",self.show_quota),("当前任务用量",self.show_usage)):
            work.addAction(title,fn).setEnabled(not asleep)
        menu.addAction("查询天气",self.manual_weather).setEnabled(not asleep)
        if getattr(self,"web",None) and self.web.server and self.web.menus:
            extra=menu.addMenu("更多")
            for m in self.web.menus:extra.addAction(m["label"],lambda checked=False,i=m["id"]:self.web.server.click(i))
        menu.addSeparator()
        menu.addAction("设置…",self.open_settings)
        if menu is self.traymenu:
            menu.addSeparator()
            for title,fn in (("收起" if self.config.get("placement")!="off" else "唤醒",self.toggle),("取消静音" if self.config.get("muted") else "静音",self.mute),("退出",QApplication.quit)):menu.addAction(title,fn)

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

    def quota_changed(self,text):
        if self.card.mode=="quota":
            self.card.display("quota",text)
        used=self.work.ledger.quota.get("used")
        if isinstance(used,(int,float)):
            band=min(5,max(0,int(used/20)))
            if self.quota_band is not None and band!=self.quota_band and self.config.get("automaticQuota"):
                self.notify(text,"","voiceNotice")
            self.quota_band=band

    def open_library(self):
        if self.library is None:
            self.library=CharacterLibrary(self)
        self.library.showNormal()
        self.library.raise_()
        self.library.activateWindow()

    def select_role(self,key,reload=False):
        if key==self.config["pack"] and not reload:
            return
        self.cancel_chat(False)
        self.serial+=1
        self.speech_cancel.set()
        self.notice_timer.stop()
        self.review_timer.stop()
        self.held_cards.clear()
        self.displayed=self.notice_key=None
        self.partial=self.caption=self.last_thread=""
        self.card.generation+=1
        self.card.close_card()
        self.card.input.clear()
        self.card.body.clear()
        self.card.portrait.picture=QPixmap()
        self.pending=None
        self.pet.physics.stop()
        self.copy.physics.stop()
        roles.select(self.config,key)
        self.character=roles.info(key)
        self.role_folder=characters.profile_folder(self.folder,key,self.config["legacyHistoryRole"])
        self.history=archive.normalize(read(self.role_folder/"history.json",[]))
        self.interaction=read(self.role_folder/"interaction.json",{})
        self.pet.load_pack()
        self.pet.setWindowTitle(self.character["nameEN"])
        self.copy.setWindowTitle(self.character["nameEN"]+" · Codex")
        self.pet.last_image=self.pet.fading=self.pet.drawn_key=None
        self.pet.last_random=""
        self.pet.resume(False)
        if getattr(self,"web",None):self.web.role_changed()
        self.work_key=self.caption_key=None
        self.present_stage(self.work.last)
        self.tray.setToolTip(self.character["name"]+" · "+self.profile)
        if self.logwindow:
            self.logwindow.setWindowTitle(self.character["name"]+" · 聊天记录")
            self.save_history()
        write(self.cfgfile,self.config)
        if self.settings:
            self.settings.refresh(True)

    def todos(self):
        if not self.tasks:
            self.tasks=Tasks(self)
        self.tasks.refresh()
        self.tasks.show()
        self.tasks.raise_()

    def open_settings(self,tab=None):
        if isinstance(tab,bool): tab=None
        if self.settings is None:
            self.settings=Settings(self)
        self.settings.show_front(tab)

    def first_launch(self,background):
        marker=DATA/"onboarding-v3.json"
        if not marker.exists() and self.profile=="main" and not (DATA/"registration.json").exists():
            self.open_wizard()
        elif not background:
            self.open_settings()

    def open_wizard(self):
        if self.wizard is None or not self.wizard.isVisible():
            if self.wizard is not None: self.wizard.deleteLater()
            self.wizard=Onboarding(self)
        self.wizard.showNormal()
        self.wizard.raise_()
        self.wizard.activateWindow()

    def finish_onboarding(self):
        api=self.config["chatSource"]=="api"
        def register():
            try:
                import service
                service.lifecycle()
                write(DATA/"connection.json",{"ok":True})
                write(DATA/"onboarding-v3.json",{"version":"0.4.3"})
                self.registrationDone.emit(api)
            except Exception as exc:
                write(DATA/"connection.json",{"ok":False,"message":str(exc)})
                self.registrationDone.emit(False)
        threading.Thread(target=register,daemon=True).start()

    def registration_finished(self,api):
        if not read(DATA/"connection.json",{}).get("ok"):
            QMessageBox.warning(None,"连接 Codex","插件注册失败。重新打开首次设置可以重试。")
            self.wizard=Onboarding(self)
            self.wizard.show()
        elif api:
            self.open_settings(3)

    def setting(self,key,value):
        if key=="pack":
            self.select_role(value)
            return
        previous = self.config.get(key)
        if key in ("chatSource","whisperSource","apiModel","apiURL","codexModel","whisperApiModel","whisperCodexModel") and previous!=value:
            self.cancel_chat(False)
            if self.card.mode=="stream": self.card.close_card()
        if self.settings and key in ("chatSource","whisperSource","apiURL","apiKeyEnv"):
            self.settings.model_sequence+=1
            self.settings.status("")
        if key=="chatSource":
            self.config.update(chat=value!="off",pendingProviderChoice=False)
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
        if key=="fullResolution":
            self.config.setdefault("fullResolutionByRole",{})[self.config["pack"]]=value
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
        if key in ("fullResolution","size") and self.pet.film:
            self.pet.film.configure(max(32,round(self.config["size"]*192/208*self.pet.devicePixelRatioF())),self.config.get("fullResolution",False))
            if key=="fullResolution" and value and not self.pet.film.high:
                self.open_library()
                self.library.feedback.setText("当前保持标准画质。点击获取 2K 高清影片，校验成功后自动切换。")
        if key=="size":
            self.pet.set_size(value)
            self.pet.host_rect=self.copy.host_rect=None
            self.apply_placement()
            self.pet.constrain()
        elif key=="shortcut":
            self.keys.bind()
        elif key=="rounds":
            self.save_history()

        if self.settings:
            self.settings.refresh()

    def mapping(self,key,value):
        self.config["mapping"][key]=value
        if key==self.pet.stage and not self.config.get("asleep"):
            self.pet.resume(False)
        write(self.cfgfile,self.config)
        self.pet.update()

    def save_position(self,surface=None):
        surface=surface or self.pet
        if self.config.get("snap"):
            area=surface.bounds()
            right=area.right()+1-surface.width()
            if abs(surface.x()-area.left())<24: surface.move(area.left(),surface.y())
            elif abs(surface.x()-right)<24: surface.move(right,surface.y())
        if surface.host_rect is not None:
            r=surface.host_rect
            self.config.update(codexX=max(0,min(1,(surface.x()-r.x())/max(1,r.width()-surface.width()))),
                               codexY=max(0,min(1,(surface.y()-r.y())/max(1,r.height()-surface.height()))))
        elif surface is self.pet and self.config.get("placement") in ("desktop","both"):
            self.config.update(x=surface.x(),y=surface.y())
        write(self.cfgfile,self.config)

    def reload_profile(self):
        values=roles.load_profile(self.cfgfile)
        self.config.update(values)
        self.select_role(values["pack"],reload=True)
        self.apply_placement();self.keys.bind()

    def center_pet(self):
        area=self.pet.bounds();self.pet.move(area.center()-self.pet.rect().center());self.save_position()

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
        if self.pet.film:
            self.pet.resume(False)
            if not sleeping and Rules(self.config).allows("我醒啦。"):self.offer("reply","我醒啦。",2,4)
            return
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
        if getattr(self,"closing",False): return
        self.closing=True
        self.tick.stop();self.placement_timer.stop();self.pet.frame.stop()
        self.pet.physics.stop();self.copy.physics.stop()
        self.pet.hide();self.copy.hide()
        self.web.close()
        if self.pet.film:self.pet.film.close()
        if self.library:self.library.close()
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
        self.speech_cancel.set()
        self.broker.close()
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
    app.setApplicationName("Codex Pet Plus")
    app.setApplicationVersion("0.4.3")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(str(ROOT/"art/cartethyia.ico")))
    font=ROOT/"art/fonts/LXGWWenKai-Regular.ttf"
    if font.exists(): QFontDatabase.addApplicationFont(str(font))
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
    import win_store
    try:
        warnings = win_store.startup()
    except Exception:
        QMessageBox.critical(None,"Codex Pet Plus","内置角色或目录验证失败，请使用已校验的 Windows 安装器修复。")
        return 1
    owner=Companion(args.profile,server)
    if warnings:
        QTimer.singleShot(1800, lambda:owner.offer("notice","请在角色库修复或重新导入 "+"、".join(warnings),2,10))
    owner.first_launch(args.background)
    try:
        return app.exec()
    finally:
        lock.unlock()


if __name__=="__main__":
    main()

