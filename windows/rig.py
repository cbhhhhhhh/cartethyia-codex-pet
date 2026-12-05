"""Qt painter for historical 0.3.1/0.3.2 articulated packs (official shared solver)."""
import json
from pathlib import Path
from PySide6.QtCore import QRectF,Qt
from PySide6.QtGui import QPixmap,QPainter
from PySide6.QtQml import QJSEngine

class Rig:
    def __init__(self,base):
        self.engine=QJSEngine()
        self.meta=json.loads((base/"motion/rig.json").read_text(encoding="utf8"))
        script=Path(__file__).resolve().parents[1]/"src/web/motion.js"
        # Only application code is evaluated. Pack JSON enters as a JS value.
        def evaluate(source):
            value=self.engine.evaluate(source)
            if value.isError():raise ValueError(value.toString())
            return value
        evaluate("var globalThis=this;")
        evaluate(script.with_name("phrases.js").read_text(encoding="utf8"))
        evaluate(script.read_text(encoding="utf8"))
        self.engine.globalObject().setProperty("roleJSON",self.engine.toScriptValue(json.dumps(self.meta,ensure_ascii=False)))
        evaluate("var actor=new PetMotion.Motion(JSON.parse(roleJSON));")
        self.cue=evaluate("(function(k,l,t,g){actor.cue(k,l,t,g<0?null:g);})")
        self.layers=evaluate("(function(t){return actor.layersAt(t);})")
        names=["body","eyes","props"]+(["arm0","arm1"] if self.meta.get("armCels") else [])
        self.images={k:QPixmap(str(base/"motion"/(k+".webp"))) for k in names}
        self.identity=None

    def frame(self,key,loop,stamp,gaze,now,size):
        if key not in self.meta["actions"]:key="@idle"
        identity=(key,loop,stamp,gaze)
        if self.identity!=identity:
            self.cue.call([self.engine.toScriptValue(v) for v in (key,bool(loop),now if self.identity is None else (stamp or now),gaze)])
            self.identity=identity
        layers=self.layers.call([self.engine.toScriptValue(now)]).toVariant()
        out=QPixmap(size)
        out.fill(Qt.transparent)
        p=QPainter(out)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.scale(size.width()/288,size.height()/312)
        for v in layers:
            show=v["show"]
            if show<=.001:continue
            tex=v["tex"];cel=int(v.get("cel") or 0);part=self.meta["parts"].get(tex)
            if part:
                pivot=part["pivot"]
                atlas=self.images["body"]
                rect=part["rect"]
                if tex=="head":
                    atlas=self.images["eyes"];w=atlas.width()/self.meta["headCells"];rect=[w*cel,0,w,atlas.height()]
                elif self.meta.get("armCels") and tex in ("arm0","arm1"):
                    atlas=self.images[tex];_,_,w,h=rect;cols=self.meta["armCels"]["columns"];rect=[cel%cols*w,cel//cols*h,w,h]
            else:
                atlas=self.images["props"];rect=self.meta["objects"][tex];pivot=[.5,.5]
            w,h=v["w"],v["h"]
            p.save();p.translate(v["x"],v["y"]);p.rotate(v["a"]);p.translate(-pivot[0]*w,-pivot[1]*h)
            if show<.999:p.setClipRect(QRectF(0,(1-show)*h,w,h*show))
            p.drawPixmap(QRectF(0,0,w,h),atlas,QRectF(*rect));p.restore()
        p.end()
        return out
