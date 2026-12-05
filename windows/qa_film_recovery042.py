"""Compare initial posters and real first frames; trigger real Media Foundation failures on fixture paths."""
import copy,json,os,sys,tempfile,time
from pathlib import Path
install,roles,output=(Path(x).resolve() for x in sys.argv[1:4])
os.environ["PET_PLUS_HOME"]=str(roles)
sys.path[:0]=[str(install/"windows"),str(install/"src")]
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from film import Film
import characters
qt=QApplication([])
def pump(f,condition,seconds=16):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        qt.processEvents()
        t=time.monotonic()
        if f.prepare(t):f.present(t)
        if condition():return
        time.sleep(.004)
    raise AssertionError((f.error,f.timeline.shown,f.timeline.wanted,list(f.decks)))
def framebits(pix):
    im=pix.toImage().scaled(128,128,Qt.IgnoreAspectRatio,Qt.SmoothTransformation).convertToFormat(QImage.Format_ARGB32_Premultiplied)
    return bytes(im.constBits())
def bounds(raw):
    ix=[i for i in range(128*128) if raw[4*i+3]>70]
    return [min(i%128 for i in ix),min(i//128 for i in ix),max(i%128 for i in ix),max(i//128 for i in ix)]
posters=[]
for role in ("cartethyia","lily","phrolova","phoebe","denia","shorekeeper","sigrika"):
    root=characters.latest_root(role);lib=characters.read(root/"pet-plus.json")
    f=Film(root,lib,128,preview=True)
    before=framebits(f.image);assert f.timeline.shown is None
    f.set_visible(True);pump(f,lambda:f.timeline.shown is not None)
    after=framebits(f.image); assert f.timeline.shown.frame==0
    delta=max(abs(x-y) for x,y in zip(bounds(before),bounds(after)))
    mae=sum(abs(x-y) for x,y in zip(before,after))/len(before)
    assert delta<=3 and mae<5,(role,delta,mae)
    posters.append(dict(role=role,posterBounds=bounds(before),firstFrameBounds=bounds(after),premultipliedMAE=round(mae,3)))
    f.set_visible(False);assert not f.decks and f.pending is None
    f.set_visible(True);pump(f,lambda:f.timeline.shown is not None and f.serial>=2)
    f.close()
with tempfile.TemporaryDirectory() as directory:
    root=characters.latest_root("cartethyia");lib=characters.read(root/"pet-plus.json")
    f=Film(root,lib,128,preview=True);f.set_visible(True)
    f.high=Path(directory) # The requested 2K cache was removed before first read.
    pump(f,lambda:f.timeline.shown is not None)
    assert not f.high and "标准画质" in f.error and f.serial>0
    f.close()
    fixture=copy.deepcopy(lib);key=next(k for k,v in fixture["clips"].items() if v["film"]["id"]=="violin")
    fixture["clips"][key]["file"]=str(Path(directory)/"broken.mp4")
    Path(fixture["clips"][key]["file"]).write_bytes(b"unreadable local QA film")
    f=Film(root,fixture,128,preview=True)
    f.set_visible(True);f.request(key)
    pump(f,lambda:f.timeline.shown is not None and f.timeline.shown.request==f.timeline.idle and key in f.failed)
    assert f.error and f.serial>=1
    f.close()
result=dict(posters=posters,hiddenDecoderClosed=True,resumePaintedAgain=True,missingHDRecoveredToStandard=True,corruptActionRecoveredToIdle=True,usedSeparateFixtures=True)
output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
print(json.dumps(result))
