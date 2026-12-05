"""Pose-preserving cuts, using the same zero-based/exclusive intervals as FilmTimeline.swift."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Request:
    key: str
    mode: str="hold"
    flipped: bool=False

@dataclass(frozen=True)
class Position:
    request: Request
    frame: int

class Timeline:
    def __init__(self,clips,idle):
        self.clips=clips
        self.wanted=self.idle=Request(idle)
        self.shown=None
        self.generation=0
        self.playing=-1

    def request(self,target):
        if not self.clips.get(target.key,{}).get("film") or (target==self.wanted and target.mode!="once"):return False
        self.generation+=1
        self.wanted=target
        if self.shown and self.shown.request==target and target.mode=="hold":self.playing=self.generation
        return True

    @property
    def leaving(self):
        return self.shown is not None and self.generation!=self.playing

    @property
    def rate(self):
        if not self.leaving:return 1.
        return 2. if "gazeIndex" in self.clips[self.shown.request.key]["film"] else 1.2

    def next(self):
        start=Position(self.wanted,0)
        pos=self.shown
        if not pos:return start
        spec=self.clips[pos.request.key]
        cut=spec["film"]
        f=pos.frame+1
        if self.leaving:
            target=self.clips[self.wanted.key]
            source_sector=cut.get("gazeIndex")
            target_sector=target["film"].get("gazeIndex")
            pairs=cut.get("exits",())
            if pos.request.mode==self.wanted.mode=="hold" and source_sector is not None and target_sector is not None and abs(source_sector-target_sector) in (1,15):
                cutoff=next((a for a,b in pairs if a>=pos.frame),spec["frames"])+4
                for out,sector,entry in cut.get("gazeJoins",()):
                    if pos.frame<=out<spec["frames"] and out<=cutoff and sector==target_sector and 0<entry<target["frames"]:
                        return Position(self.wanted,entry) if out==pos.frame else Position(pos.request,f)
            for a,b in pairs:
                if a==pos.frame and a<b<spec["frames"]:return Position(pos.request,b)
        elif pos.request.mode=="hold" and cut.get("sustain") and f==cut["sustain"][1]:
            return Position(pos.request,cut["sustain"][0])
        if f<spec["frames"]:return Position(pos.request,f)
        if not self.leaving and pos.request.mode=="once":return Position(self.idle,0)
        return start

    def present(self,pos):
        if pos.frame==0 or (pos.request==self.wanted and (not self.shown or self.shown.request!=pos.request)):
            if not self.leaving and self.shown and self.shown.request.mode=="once" and pos.request==self.idle:
                self.generation+=1
                self.wanted=self.idle
            self.playing=self.generation
        self.shown=pos

def distance(cut,frame):
    pts=cut.get("stride")
    if pts and pts[-1][-1]>0:
        if frame>=pts[-1][0]:return 1.
        for (a,ad),(b,bd) in zip(pts,pts[1:]):
            if a<=frame<b:return (ad+(frame-a)*(bd-ad)/(b-a))/pts[-1][1]
        return 0.
    if cut.get("travelFrames"):
        a,b=cut["travelFrames"]
        t=min(1.,max(0.,(frame-a)/max(1,b-a-1)))
        return t*t*(3-2*t)
    return 0.
