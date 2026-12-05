"""Record only the installed pet QWidget (including its real layered-window painting).
Replay each Mac recording's scripted requests against an isolated Windows GUI.
The separate Win32 test drives the physical pointer, foreground and fullscreen.
"""
import argparse,json,math,os,subprocess,sys,tempfile,time
from pathlib import Path
ap=argparse.ArgumentParser()
ap.add_argument("install",type=Path);ap.add_argument("roles",type=Path);ap.add_argument("out",type=Path)
ap.add_argument("--roles",dest="pick",nargs="+");ap.add_argument("--cases",nargs="+",default=["handoff","work","sleep","gaze"])
a=ap.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
repo=Path(__file__).resolve().parents[1];base=a.install.resolve()
tmp=tempfile.TemporaryDirectory()
os.environ.update(LOCALAPPDATA=tmp.name,CODEX_HOME=str(Path(tmp.name)/"codex"),PET_PLUS_HOME=str(a.roles.resolve()))
sys.path[:0]=[str(base/"windows"),str(base/"src")]
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPoint,QTimer,Qt
from PySide6.QtGui import QImage,QPainter
from PySide6.QtNetwork import QLocalServer
from app import Companion
import pet
app=QApplication([]);app.setQuitOnLastWindowClosed(False)
o=Companion("qa-film-windows",QLocalServer())
p=o.pet
cfg=o.config
cfg.update(muted=True,randomActions=False,whispers=False,chat=False,notifications=False,snap=False,placement="desktop",hideFullscreen=False,size=208,x=76,y=76)
o.apply_placement();p.move(76,76);p.show()
class ControlledCursor:
    sector=None
    @classmethod
    def pos(cls):
        c=p.frameGeometry().center()
        if cls.sector is None:return c+QPoint(2200,2200)
        t=cls.sector*math.pi/8
        return c+QPoint(round(275*math.sin(t)),round(-275*math.cos(t)))
pet.QCursor=ControlledCursor
results=[]
selected=a.pick or list(json.loads((repo/"characters/index-042.json").read_bytes())["characters"])
jobs=[(r if isinstance(r,str) else r["id"],case) for r in selected for case in a.cases]
class Recording:
    def start(self):
        if not jobs:
            (out/"windows.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf8");app.quit();return
        self.role,self.case=jobs.pop(0);ControlledCursor.sector=None
        cfg.update(asleep=False)
        o.select_role(self.role,reload=True)
        o.pet.state=o.pet.stage="idle";p.resume(False)
        self.dir=out/self.role;self.dir.mkdir(exist_ok=True)
        ref=json.loads((repo/"docs/qa/0.4.2"/self.role/(self.case+".json")).read_bytes())
        self.requests=[(v,ref[max(0,i-1)].get("action","")) for i,v in enumerate(ref) if "request" in v]
        self.expected={v["action"] for v in ref if "action"in v}
        self.mac_end=ref[-1]["seconds"]
        self.trace=[];self.used=set();self.seq=[];self.frame_last=None
        self.n=0;self.produced=0;self.paint_times=[];self.repeated=0;self.error=""
        self.start_time=time.monotonic()
        self.video=subprocess.Popen(["ffmpeg","-nostdin","-y","-loglevel","error","-f","rawvideo","-pix_fmt","bgra","-s","192x208","-r","24","-i","pipe:0","-an","-c:v","libx264","-threads","2","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(self.dir/(self.case+".mp4"))],stdin=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        self.timer.start()
    def drawn(self,key,frame):
        if not self.timer.isActive():return
        now=time.monotonic()-self.start_time
        name=p.film.ids[key]
        if not self.frame_last or self.frame_last[0]!=key or frame!=self.frame_last[1]+1:self.trace.append(dict(action=name,frame=frame,seconds=round(now,3)))
        self.used.add(name);self.seq.append([round(now*1000),key,frame]);self.frame_last=(key,frame);self.paint_times.append(now)
    def request(self,request):
        k=request["request"]
        if k in p.clips:o.perform(k,False)
        elif k.startswith("sector "):ControlledCursor.sector=int(k.split()[1])
        elif k=="release":ControlledCursor.sector=None
        elif k in ("sleep","wake"):o.sleep_toggle()
        else:o.state(dict(thread="00000000-0000-4000-8000-000000000042",turn="film-qa",state=k,presentation=k))
    def tick(self):
        try:self.advance()
        except Exception as e:
            import traceback
            traceback.print_exc();self.error=repr(e);self.end()
    def advance(self):
        now=time.monotonic()-self.start_time
        if self.requests and p.film.timeline.shown:
            req,prev=self.requests[0];pos=p.film.timeline.shown
            if now>=req["seconds"] and (not prev or pos.request.key==prev) and pos.frame>=req.get("duringFrame",0)-1:
                self.trace.append(dict(request=req["request"],duringFrame=pos.frame,seconds=round(now,3)))
                self.request(req);self.requests.pop(0)
        need=int(now*24)+1
        if need>self.produced:
            src=p.grab()
            frame=QImage(192,208,QImage.Format_ARGB32_Premultiplied);frame.fill(0xff334052)
            painter=QPainter(frame);painter.setRenderHint(QPainter.SmoothPixmapTransform);painter.drawPixmap(frame.rect(),src);painter.end()
            data=bytes(frame.constBits())
            while self.produced<need:
                self.video.stdin.write(data);self.produced+=1
        if not self.requests and self.expected<=self.used and now>self.mac_end+.45 and p.film.timeline.shown and p.film.timeline.shown.request==p.film.timeline.idle:self.end()
        elif now>self.mac_end+22:
            self.error="Missing request or frame: "+str([r[0]["request"] for r in self.requests])+" "+str(sorted(self.expected-self.used));self.end()
    def end(self):
        self.timer.stop();self.video.stdin.close();rc=self.video.wait(timeout=15)
        if rc:self.error+=" encoder error"
        continuous=[(b[0]-a[0]) for a,b in zip(self.seq,self.seq[1:]) if b[1]==a[1] and b[2]==a[2]+1 and b[0]-a[0]<2500]
        continuous.sort()
        row=dict(role=self.role,scenario=self.case,drawnFrames=len(self.seq),videoFrames=self.produced,seconds=round(time.monotonic()-self.start_time,3),intervalMedianMs=continuous[len(continuous)//2] if continuous else None,intervalP95Ms=continuous[int((len(continuous)-1)*.95)] if continuous else None,expectedActions=len(self.expected),seenExpected=len(self.expected&self.used),error=self.error)
        results.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
        (self.dir/(self.case+".json")).write_text(json.dumps(dict(summary=row,events=self.trace),ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        QTimer.singleShot(120,self.start)
s=Recording();s.timer=QTimer(interval=15,timerType=Qt.PreciseTimer);s.timer.timeout.connect(s.tick);p.filmFrame.connect(s.drawn)
QTimer.singleShot(60,s.start);app.exec()
if any(r["error"] for r in results):sys.exit(1)
