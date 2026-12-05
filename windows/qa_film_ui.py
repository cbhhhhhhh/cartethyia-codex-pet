"""Exercise the staged or installed GUI with a disposable profile and no private data."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
target=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
temp=tempfile.TemporaryDirectory()
os.environ.update(LOCALAPPDATA=temp.name,PET_PLUS_HOME=str(Path(temp.name)/"CartethyiaPet"),CODEX_HOME=str(Path(temp.name)/"Codex"))
sys.path[:0]=[str(target/"windows"),str(target/"src")]
from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import QApplication,QMenu
import characters
from app import Companion
app=QApplication([])
server=QLocalServer()
o=Companion("qa-film",server)
o.config.update(randomActions=False,focus=True)
checks={}
errors=[]
def step(fn):
    def run():
        try:fn()
        except BaseException as e:
            import traceback
            traceback.print_exc()
            errors.append(repr(e))
    return run
def controls():
    o.open_settings()
    assert o.settings.tabs.count()==8
    checks["tabs"]=[o.settings.tabs.tabText(i) for i in range(o.settings.tabs.count())]
    menu=QMenu();o.fill_menu(menu)
    top=menu.actions()
    a=next(i.menu() for i in top if i.text()=="点播动作")
    assert len([x for x in a.actions() if x.text() in o.pet.clips])==12
    checks["manual"]=12
    o.open_library()
    assert o.library.list.count()==7 and len(o.library.installed)==1
    checks["catalog"]=7
    o.library.hide();o.settings.hide()
    s=o.web.open(False)
    import urllib.request as u,urllib.error
    url=s.origin+"/v1/state"
    try:u.urlopen(url)
    except urllib.error.HTTPError as e:assert e.code==403
    else:raise AssertionError("unprotected stage")
    def get(path):
        return u.urlopen(u.Request(s.origin+path,headers={"Authorization":"Bearer "+s.token}),timeout=3)
    assert json.load(get("/v1/state"))["pack"]=="cartethyia"
    key=next(iter(o.pet.clips))
    import urllib.parse
    with get("/v1/film/"+urllib.parse.quote(key)) as response:assert response.read(12)[4:8]==b"ftyp"
    checks["stage"]=True
    o.perform(next(iter(o.pet.clips)),False)
def classic():
    assert o.pet.film and o.pet.film.timeline.shown
    checks["nativeFilm"]=True
    o.web.close()
    characters.select_edition("cartethyia",True);o.select_role("cartethyia",reload=True)
    assert o.pet.rig and not o.pet.film
    o.pet.play(next(iter(o.pet.clips)))
    assert not o.pet.image().isNull()
    checks["classicRig"]=True
def finish():
    try:
        characters.select_edition("cartethyia",False);o.select_role("cartethyia",reload=True)
        assert o.pet.film
        checks["restoreFilm"]=True
    except Exception as e:errors.append(repr(e))
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(dict(checks=checks,errors=errors),ensure_ascii=False,indent=2),encoding="utf8")
    app.quit()
QTimer.singleShot(350,step(controls));QTimer.singleShot(2500,step(classic));QTimer.singleShot(5000,finish)
app.exec()
print(json.dumps(dict(checks=checks,errors=errors),ensure_ascii=False))
if errors:sys.exit(1)
