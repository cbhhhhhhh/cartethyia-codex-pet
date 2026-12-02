"""Transparent Windows character surface. Qt uses a per-pixel layered HWND."""
import hashlib
import math
import os
import random
import time
from collections import deque
from pathlib import Path
from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QGuiApplication, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QWidget
from common import CLIPS, read
from characters import root as role_root

ROWS = ["idle","running-right","running-left","waving","jumping","failed","waiting","running","review"]
COUNTS = [6,8,8,4,5,8,6,6,6]
FLAGS = Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint


class MotionSurface(QWidget):
    clicked = Signal()
    menuAt = Signal(object)
    hovered = Signal(bool)
    positioned = Signal()
    settled = Signal()
    held = Signal()
    released = Signal()
    impacted = Signal(float)

    def __init__(self, config):
        super().__init__(None, FLAGS | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.config = config
        self.host_rect = None
        self.samples = deque()
        self.drag = self.travel = self.velocity = None
        self.physics = QTimer(self, interval=16, timerType=Qt.PreciseTimer)
        self.physics.timeout.connect(self.fly)

    def bounds(self, point=None):
        if self.host_rect is not None:
            return self.host_rect
        screen = QGuiApplication.screenAt(point or self.frameGeometry().center()) or self.screen() or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def constrain(self, screen=None):
        area = screen or self.bounds()
        self.move(max(area.left(),min(self.x(),area.right()+1-self.width())),
                  max(area.top(),min(self.y(),area.bottom()+1-self.height())))

    def enterEvent(self,event):
        self.hovered.emit(True)

    def leaveEvent(self,event):
        self.hovered.emit(False)

    def moveEvent(self,event):
        self.positioned.emit()

    def mousePressEvent(self,event):
        if event.button()==Qt.RightButton:
            self.menuAt.emit(event.globalPosition().toPoint())
        elif event.button()==Qt.LeftButton:
            self.physics.stop()
            self.travel = None
            self.drag = event.globalPosition().toPoint()-self.pos()
            self.origin = event.globalPosition().toPoint()
            self.samples.clear()
            self.samples.append((time.monotonic(), self.origin))
            self.moved = False
            self.reverse = False
            self.grabMouse()

    def mouseDoubleClickEvent(self,event):
        self.mousePressEvent(event)
        self.reverse = True

    def mouseMoveEvent(self,event):
        if self.drag is None:
            return
        pos = event.globalPosition().toPoint()
        if (pos-self.origin).manhattanLength()>4:
            self.moved = True
        if self.moved:
            if len(self.samples)==1:
                self.held.emit()
            self.move(pos-self.drag)
            self.constrain(self.bounds(pos))
            now = time.monotonic()
            self.samples.append((now,pos))
            while len(self.samples)>1 and self.samples[0][0]<now-.75:
                self.samples.popleft()

    def mouseReleaseEvent(self,event):
        if event.button()!=Qt.LeftButton or self.drag is None:
            return
        self.releaseMouse()
        self.drag = None
        if not self.moved:
            self.clicked.emit()
            return
        self.released.emit()
        now = time.monotonic()
        last, end = self.samples[-1]
        start, prev = self.samples[0]
        distance = sum(math.hypot((b-a).x(),(b-a).y()) for (_,a),(_,b) in zip(self.samples,list(self.samples)[1:]))
        delta = end-prev
        dt = max(.04,last-start)
        recent, p = next(((t,p) for t,p in self.samples if t>=last-.17),(start,prev))
        v = end-p
        vx,vy = v.x()/max(.035,last-recent), v.y()/max(.035,last-recent)
        if now-last>=.18:
            self.settled.emit()
            return
        if self.reverse:
            vx,vy = (self.origin-end).x()*8,(self.origin-end).y()*8
        elif distance>75 and distance>1.55*math.hypot(delta.x(),delta.y()) and distance/dt>240:
            vx,vy = random.choice((-1,1))*max(850, self.bounds().width()*.95),-480
        elif math.hypot(vx,vy)<420:
            self.settled.emit()
            return
        force = self.config.get("throwForce",1)
        vx,vy=vx*force,vy*force
        self.velocity = [max(-3000,min(3000,vx)),max(-1800,min(1800,vy))]
        self.fx,self.fy = self.x(),self.y()
        self.arena = self.bounds()
        self.last = now
        self.physics.start()

    def travel_bounds(self, launch_screen=None):
        if self.host_rect is not None:
            return self.host_rect
        current = self.bounds()
        if self.config.get("lockScreen"):
            return launch_screen if launch_screen is not None else current
        body = self.frameGeometry()
        result = current.adjusted(0,0,0,0)
        displays = [s.availableGeometry() for s in QGuiApplication.screens()]
        for _ in displays:
            before = result.getRect()
            for area in displays:
                if area.top() <= body.top() and body.bottom() <= area.bottom():
                    if result.right()+1 == area.left(): result.setRight(area.right())
                    if result.left() == area.right()+1: result.setLeft(area.left())
                if area.left() <= body.left() and body.right() <= area.right():
                    if result.bottom()+1 == area.top(): result.setBottom(area.bottom())
                    if result.top() == area.bottom()+1: result.setTop(area.top())
            if before == result.getRect(): break
        return result

    def fly(self):
        now = time.monotonic()
        dt,self.last = min(.04,now-self.last),now
        vx,vy = self.velocity
        vy += self.config.get("gravity",1400)*dt
        self.fx += vx*dt
        self.fy += vy*dt
        area = self.travel_bounds(self.arena)
        left,right = area.left(),area.right()+1-self.width()
        top,bottom = area.top(),area.bottom()+1-self.height()
        if self.fx<left or self.fx>right:
            self.fx=max(left,min(right,self.fx))
            self.impacted.emit(abs(vx))
            vx *= -self.config.get("rebound",.78)
        if self.fy<top or self.fy>=bottom:
            self.fy=max(top,min(bottom,self.fy))
            self.impacted.emit(abs(vy))
            vy *= -self.config.get("rebound",.78)
            if self.fy==bottom:
                vx *= math.exp(-self.config.get("friction",2.5)*dt)
                if abs(vy)<35:
                    vy=0
        self.velocity=[vx,vy]
        self.move(round(self.fx),round(self.fy))
        if self.fy>=bottom-1 and abs(vy)<35 and abs(vx)<15:
            self.physics.stop()
            self.settled.emit()



class Pet(MotionSurface):
    painted = Signal(str)
    rendered = Signal(QPixmap)
    def __init__(self, config):
        super().__init__(config)
        self.setWindowTitle("Cartethyia")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.config = config
        self.state = "idle"
        self.last_painted = ""
        self.action = ""
        self.until = 0
        self.started = 0
        self.travel = None
        self.samples = deque()
        self.drag = None
        self.velocity = None
        self.drawn_key=None
        self.last_image=None
        self.fading=None
        self.blend_start=0
        self.blend_timer=QTimer(self,interval=16)
        self.blend_timer.timeout.connect(self.update)
        self.held_surface = None
        self.facing_right = self.mirrored = False
        self.purpose = self.last_random = ""
        self.stage = "idle"
        self.next_idle = time.monotonic()+2.7
        self.load_pack()
        self.set_size(config["size"])
        self.frame = QTimer(self, interval=125)
        self.frame.timeout.connect(self.advance)
        self.frame.start()
        self.move(config["x"],config["y"])
        self.constrain()

    def load_pack(self):
        key = self.config["pack"]
        base = role_root(key)
        meta = read(base/"pet.json", {})
        sheet = base/Path(meta.get("spritesheetPath","spritesheet.webp")).name
        self.sheet = QPixmap(str(sheet))
        if self.sheet.width() != 1536 or self.sheet.height() not in (1872,2288):
            base = role_root("cartethyia")
            sheet = base/"spritesheet.webp"
            self.sheet = QPixmap(str(sheet))
        self.tiles = None
        self.tiles_cache = {}
        digest = hashlib.sha256(sheet.read_bytes()).hexdigest()
        for candidate in (base,):
            spec = read(candidate/"pet.json",{})
            tiles = spec.get("displayTiles","")
            if tiles and Path(tiles).name == tiles and spec.get("displayBaseSHA256")==digest:
                self.tiles = candidate/tiles
                break
        self.cliproot = base
        self.library = read(base/"pet-plus.json", {})
        self.clips = self.library.get("clips",{})
        self.idle_clips = self.library.get("idle",[])
        self.behavior = read(self.cliproot/"behavior.json",{}) if self.clips else {}
        self.cached = ("", None)
        self.action = self.purpose = ""
        self.travel = None

    def set_size(self, height):
        self.setFixedSize(round(height*192/208), height)
        self.update()

    @staticmethod
    def frame_index(spec, elapsed):
        timeline = spec.get("timeline") or range(max(1,spec["frames"]))
        return timeline[int(max(0,elapsed)*spec.get("fps",8)) % len(timeline)]

    def image(self):
        action = self.action or self.config["mapping"].get(self.stage,"idle")
        action = action.removeprefix("clip:")
        if action in self.clips:
            spec = self.clips[action]
            if self.cached[0] != action:
                path = (self.cliproot/spec["file"]).resolve()
                self.cached = (action,QPixmap(str(path)) if path.is_relative_to(self.cliproot.resolve()) else QPixmap())
            sheet = self.cached[1]
            width = sheet.width()//max(1,spec["frames"])
            if width:
                index = self.frame_index(spec,time.monotonic()-self.started)
                frame = sheet.copy(index*width,0,width,sheet.height())
                return frame.transformed(QTransform().scale(-1,1)) if self.mirrored else frame
        row = ROWS.index(action) if action in ROWS else 0
        index = int(time.monotonic()*8)%COUNTS[row]
        if not self.action and row == 0 and self.sheet.height() == 2288 and not (
            self.held_surface or self.physics.isActive() or self.config.get("asleep")
        ):
            diff = QCursor.pos() - self.frameGeometry().center()
            distance = math.hypot(diff.x(), diff.y())
            if self.width() * .52 < distance < self.height() * 2.6:
                direction = round(math.atan2(diff.x(), -diff.y()) * 8 / math.pi) % 16
                row, index = 9 + direction // 8, direction % 8
        if self.tiles:
            key=(row,index)
            if key not in self.tiles_cache:
                if len(self.tiles_cache)>=12:
                    del self.tiles_cache[next(iter(self.tiles_cache))]
                self.tiles_cache[key]=QPixmap(str(self.tiles/f"{row}-{index}.webp"))
            if not self.tiles_cache[key].isNull():
                return self.tiles_cache[key]
        return self.sheet.copy(index*192,row*208,192,208)

    def pick(self, pool, previous=""):
        pool = [k for k in (pool or [])[:256] if k in self.clips]
        pool = [k for k in pool if k!=previous] or pool
        return random.choices(pool, [min(16,max(1,self.clips[k].get("weight",1))) for k in pool])[0] if pool else ""

    def next_pool(self, roll, category_roll, fixed):
        plan=self.behavior
        w=plan.get("weights",{})
        threshold=w.get("idle",10)
        if roll*100<threshold:
            return "idle",plan.get("idle",self.idle_clips)
        if not fixed:
            for group,key in (("turn","turn"),("move","moves")):
                threshold+=w.get(group,5)
                if roll*100<threshold:
                    return group,plan.get(key,[])
        groups=[g for g in plan.get("categories",[]) if g["weight"]>0 and g["actions"]]
        groups=[g for g in groups if not (self.facing_right and g.get("noMirror"))] or groups
        pick=category_roll*sum(g["weight"] for g in groups)
        for group in groups:
            pick-=group["weight"]
            if pick<=0:
                return "action",group["actions"]
        return "idle",self.idle_clips

    def idle_step(self):
        if not self.config.get("randomActions") or self.held_surface is not None or self.drag is not None or self.physics.isActive():
            return
        kind,pool=self.next_pool(random.random(),random.random(),not self.config.get("roaming"))
        if kind=="move" and self.travel_bounds().width()-self.width()<=12:
            kind,pool=self.next_pool(.99,random.random(),True)
        key=self.pick(pool,self.last_random)
        if key:
            self.last_random=key
            self.play(key,kind)

    def gesture(self, group):
        if not self.config.get("asleep") and not (group=="impacts" and self.action in self.behavior.get(group,[])):
            key=self.pick(self.behavior.get(group),self.action)
            if key:
                self.play(key,group)

    def resume(self, neutral=True):
        previous=self.action
        self.action=self.purpose=""
        self.travel=None
        self.mirrored=False
        self.frame.setInterval(125)
        if self.config.get("asleep"):
            key=self.pick(self.library.get("sleep"))
            if key: self.play(key,"sleep")
        elif self.stage!="idle":
            self.work_pose(previous)
        elif neutral and self.config.get("randomActions"):
            key=self.pick(self.behavior.get("idle"))
            if key: self.play(key,"idle")
        self.next_idle=time.monotonic()+2.7
        self.update()

    def work_pose(self, previous=""):
        defaults={"thinking":"review","working":"running","review":"review","waiting-for-approval":"waiting","success":"jumping","error":"failed"}
        mapped=self.config["mapping"].get(self.stage,"idle")
        pool=self.behavior.get("work",{}).get(self.stage,{}).get("clips",[]) if mapped==defaults.get(self.stage) else []
        key=self.pick(pool, previous) or mapped
        self.play(key,"terminal" if self.stage in ("success","error") else "work")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        key=self.action or self.config["mapping"].get(self.stage,"idle")
        frame=self.image()
        now=time.monotonic()
        if key!=self.drawn_key:
            self.fading=self.last_image
            self.blend_start=now
            self.drawn_key=key
            if self.fading is not None: self.blend_timer.start()
        t=(now-self.blend_start)/.18
        if self.fading is not None and t<1:
            incoming = frame
            frame = QPixmap(incoming.size())
            frame.fill(Qt.transparent)
            blend = QPainter(frame)
            blend.setRenderHint(QPainter.SmoothPixmapTransform)
            blend.setOpacity(1-t)
            blend.drawPixmap(frame.rect(),self.fading)
            blend.setCompositionMode(QPainter.CompositionMode_Plus)
            blend.setOpacity(t)
            blend.drawPixmap(frame.rect(),incoming)
            blend.end()
        else:
            self.fading=None
            self.blend_timer.stop()
        self.last_image=frame
        painter.drawPixmap(self.rect(),frame)
        painter.end()
        self.rendered.emit(frame)
        if self.state!=self.last_painted:
            self.last_painted=self.state
            self.painted.emit(self.state)

    def play(self, action, purpose="manual"):
        action = action.removeprefix("clip:")
        self.action, self.purpose = action, purpose
        self.started = time.monotonic()
        self.mirrored = self.facing_right and purpose in ("idle","turn","move","action")
        spec = self.clips.get(action, {})
        steps = len(spec.get("timeline",[])) or spec.get("frames",16)
        self.until = self.started + steps/max(1,spec.get("fps",8))
        self.travel = None
        if spec.get("travel") and (purpose=="manual" or self.config.get("roaming")) and self.state == "idle" and self.drag is None and self.isVisible():
            area = self.travel_bounds()
            left, right = self.x()-area.left(), area.right()+1-self.width()-self.x()
            direction = -1 if right < 70 else 1 if left < 70 else (1 if self.facing_right else -1) if purpose!="manual" else random.choice((-1,1))
            distance = min(70 if spec["travel"] == "float" else 126, right if direction > 0 else left)
            self.physics.stop()
            self.travel = (self.pos(), spec["travel"], direction*max(0,distance), min(44,self.y()-area.top()))
        self.frame.setInterval(33 if self.travel else round(1000/max(1,spec.get("fps",8))))
        self.update()

    def advance(self):
        now = time.monotonic()
        if self.travel:
            start, motion, span, rise = self.travel
            if self.state == "idle" and self.drag is None:
                t = min(1, (now-self.started)/(self.until-self.started))
                offset = math.sin(math.pi*t) if motion == "return" else t*t*(3-2*t)
                self.move(start + QPoint(round(span*offset), -round(rise*math.sin(math.pi*t)) if motion=="float" else 0))
            else:
                self.travel = None
        if self.action and now >= self.until:
            if self.travel:
                self.settled.emit()
            purpose=self.purpose
            if purpose=="turn":
                self.facing_right=not self.facing_right
            if purpose in ("action","idle","turn","move") and self.stage=="idle":
                self.action=self.purpose=""
                self.travel=None
                self.idle_step()
            elif purpose=="drag" and self.held_surface is not None:
                self.play(self.action,"drag")
            else:
                self.resume(neutral=purpose!="work")
        elif not self.action and self.stage=="idle" and now>=self.next_idle:
            self.next_idle=now+2.7
            self.idle_step()
        self.update()

    def hideEvent(self,event):
        self.blend_timer.stop()
        self.fading=None
        super().hideEvent(event)

