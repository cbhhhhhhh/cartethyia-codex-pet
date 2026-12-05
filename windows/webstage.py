"""Bridge the opt-in, authenticated local stage to the Qt GUI thread."""
import time
from PySide6.QtCore import QObject,QTimer,Signal,QUrl
from PySide6.QtGui import QDesktopServices
from common import DATA
from dialogue import Rules,gallery
from local_api import LocalStage
import reminders

class WebStage(QObject):
    command=Signal(object)
    def __init__(self,owner):
        super().__init__(owner)
        self.owner=owner
        self.server=None
        self.view={}
        self.role_generation=0
        self.command.connect(self.run)
        self.timer=QTimer(self,interval=160)
        self.timer.timeout.connect(self.sample)
        self.sequence=None
        self.browser_only=False
        self.menus=[]
        self.lease=False
    def open(self,browser=True):
        if not self.server:
            self.sample()
            self.server=LocalStage(self.owner.folder,self.command.emit,lambda:self.view.copy(),self.owner.role_folder)
            self.role_changed()
            self.timer.start()
        if browser:QDesktopServices.openUrl(QUrl(self.server.url))
        return self.server
    def role_changed(self):
        self.role_generation+=1
        self.sequence=None
        if not self.server:return
        o=self.owner
        self.server.folder=o.role_folder
        self.view={"gallery":[{k:v for k,v in item.items() if k!="file"} for item in gallery(o.role_folder,o.config["pack"]).values()]}
        self.sample()
    def sample(self):
        o=self.owner;p=o.pet;f=p.film
        active=self.server is not None and time.monotonic()-self.server.last_visible<4
        if f and not p.isVisible():
            if active:
                f.set_visible(True)
                if not self.browser_only:self.timer.setInterval(24)
                self.browser_only=True
                now=time.monotonic()
                if f.prepare(now):f.present(now)
            elif self.browser_only:
                f.set_visible(False);self.browser_only=False;self.timer.setInterval(160)
        elif self.browser_only:
            self.browser_only=False;self.timer.setInterval(160)
        pos=f.timeline.shown if f else None
        rate=f.timeline.rate if f else 1
        cur=time.monotonic()
        item=self.view.copy()
        body=o.card.body.text() if o.card.isVisible() else ""
        if item.get("bubble")!=body:item["bubbleId"]=item.get("bubbleId",0)+1
        item.update(pack=o.config["pack"],characterName=o.character["name"],roleToken=str(self.role_generation),
            state=p.state,action=("clip:"+p.action if p.action in p.clips else p.action or "idle"),
            clipStart=round((time.time()-(cur-p.started))*1000) if p.started else 0,
            clipLoop=p.purpose in ("sleep","drag","work"),gazeIndex=-1,asleep=bool(o.config.get("asleep")),
            size=o.config["size"],pose=f"{p.x()},{p.y()}",bubble=body,duration=0,
            clientVisible=p.isVisible(),quota=o.work.quota,throwForce=o.config.get("throwForce",1))
        if pos:
            item.update(action="clip:"+pos.request.key,filmAction=pos.request.key,filmNext=f.timeline.wanted.key,
                filmRate=0 if f.rest>cur else rate,filmFlip=pos.request.flipped,
                clipStart=round((time.time()-pos.frame/(24*rate))*1000),clipLoop=pos.request.mode=="hold")
        else:item.update(filmAction="",filmNext="",filmRate=1,filmFlip=False)
        self.view=item
    def close(self):
        self.timer.stop();self.sequence=None
        if self.browser_only and self.owner.pet.film:self.owner.pet.film.set_visible(False)
        self.browser_only=False
        if self.server:self.server.close();self.server=None
    def run(self,m):
        if not self.server:return
        o=self.owner;p=o.pet;op=m["op"]
        if op=="play":p.play(m["action"])
        elif op=="say":
            s=str(m.get("text",""))[:1600]
            if Rules(o.config).allows(s):o.offer("reply",s,3,7)
        elif op=="chat":o.chat(m["text"],m.get("image"))
        elif op=="whisper":o.chat("",None,True,picture=str(m.get("picture",""))[:80],mode="manual")
        elif op=="cancel":o.cancel_chat()
        elif op=="dismiss":o.card.close_card()
        elif op in ("sleep","wake"):
            if bool(o.config.get("asleep"))!=(op=="sleep"):o.sleep_toggle()
        elif op=="move":
            p.move(round(m["x"]),round(m["y"]));p.constrain();o.save_position()
        elif op=="throw":
            p.velocity=[float(m["x"]),float(m["y"])];p.fx,p.fy=p.x(),p.y()
            p.arena=p.bounds();p.last=time.monotonic();p.physics.start()
        elif op=="todos":o.todos()
        elif op=="todo-add":reminders.add(DATA,m)
        elif op=="todo-toggle":reminders.toggle(DATA,m.get("id",""))
        elif op=="todo-delete":reminders.delete(DATA,m.get("id",""))
        elif op=="history-delete":
            ident=m.get("id","")
            o.history=[v for v in o.history if v.get("id")!=ident];o.save_history()
        elif op=="weather":o.manual_weather()
        elif op=="usage":o.show_usage()
        elif op=="usage-close":o.card.close_card()
        elif op=="quota":o.show_quota()
        elif op=="focus-thread":o.jump(m.get("thread",""))
        elif op=="clear":o.clear()
        elif op=="menus":self.menus=m["items"]
        elif op=="lease":self.lease=m["held"]
        elif op=="stop-sequence":
            if self.sequence in self.server.playbacks:self.server.playbacks[self.sequence]["status"]="stopped"
            self.sequence=None;p.resume(False)
        elif op=="sequence":
            ident=self.sequence=m["id"]
            def step(i):
                if self.sequence!=ident or not self.server:return
                if i>=len(m["steps"]):
                    self.server.playbacks[ident].update(index=i,status="done");self.sequence=None;return
                s=m["steps"][i];p.play(s["action"])
                self.server.playbacks[ident].update(index=i,status="playing")
                QTimer.singleShot(round(float(s.get("seconds",2.4))*1000),lambda:step(i+1))
            step(0)
        self.sample()
