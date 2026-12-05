"""Real installed controls for movie export, 2K previews, edition preferences and missing Lily."""
import json,os,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
install,rolehome,out=[Path(i).resolve() for i in sys.argv[1:4]]
tmp=tempfile.TemporaryDirectory()
os.environ.update(LOCALAPPDATA=tmp.name,CODEX_HOME=str(Path(tmp.name)/"codex"),PET_PLUS_HOME=str(rolehome))
sys.path[:0]=[str(install/"windows"),str(install/"src")]
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication,QFileDialog,QMenu
from PySide6.QtNetwork import QLocalServer
import characters,roles
from common import read,write
from app import Companion
from movie_library import Preview
app=QApplication([]);app.setQuitOnLastWindowClosed(False)
o=Companion("qa-hd",QLocalServer())
def until(f,ms=8000):
    end=time.monotonic()+ms/1000
    while time.monotonic()<end:
        app.processEvents()
        if f():return
        time.sleep(.009)
    raise AssertionError("No drawn frame before timeout")
try:
    o.config.update(randomActions=False,muted=True)
    o.open_library();lib=o.library
    assert len([lib.list.item(i) for i in range(lib.list.count())])==7
    key=o.pet.film.ids["violin"];lib.actions.setCurrentText(key)
    prior=o.pet.film.timeline.wanted
    lib.open_hd();preview=lib.large.findChild(Preview)
    until(lambda:preview.player and preview.player.timeline.shown and preview.player.timeline.shown.frame>=3)
    assert o.pet.film.timeline.wanted==prior and preview.player.high and preview.player.high.is_relative_to(rolehome)
    deck=preview.player.decks[key]
    assert Path(deck.child.args[1]).is_relative_to(rolehome/"film-2k")
    temp=Path(tmp.name)/"transparent.mov"
    with patch.object(QFileDialog,"getSaveFileName",return_value=(str(temp),"")):lib.save_master()
    master=o.pet.clips[key]["film"]["master"]
    assert characters.digest(temp)==json.loads((o.pet.cliproot/"checksums.json").read_bytes())[master]
    lib.large.close();lib.hide()
    o.setting("fullResolution",True);o.perform(key,False)
    until(lambda:key in o.pet.film.decks and o.pet.film.timeline.shown and o.pet.film.timeline.shown.request.key==key)
    assert Path(o.pet.film.decks[key].child.args[1]).is_relative_to(rolehome/"film-2k")
    o.setting("fullResolution",False)
    assert o.pet.film.high is None
    # Unrelated picture-memory writes must never erase the recent performances.
    names=[k for k,v in o.pet.clips.items() if not v.get("system")][:4]
    for k in names:o.perform(k,False)
    o.interaction["recent"]="calm-0"
    menu=QMenu();o.fill_menu(menu);top=menu.actions()
    sub=next(i.menu() for i in top if i.text()=="点播动作");items=sub.actions()
    recent=next(i.menu() for i in items if i.text()=="最近点播")
    assert [i.text() for i in recent.actions()]==list(reversed(names[-3:]))
    # Actual profile migration with only the bundled Cat and an explicit opt-out.
    os.environ["PET_PLUS_HOME"]=str(Path(tmp.name)/"empty-role-home")
    loc=Path(tmp.name)/"missing-profiles/main/config.json";sample=roles.defaults()|dict(characterSchema=1,pack="lily",persona="LILY_PRIVATE_TEST",mapping={"working":"clip:old-only"})
    write(loc,sample);restored=roles.load_profile(loc)
    assert restored["pack"]=="cartethyia" and restored["pendingPackRestore"]=="lily"
    assert restored["rolePreferences"]["lily"]["persona"]=="LILY_PRIVATE_TEST"
    o.config.update(restored);o.open_library();lib.keep_cart();assert "pendingPackRestore" not in read(o.cfgfile,{})
    # Closed network/invalid archive remain recoverable with the existing pack.
    with patch.object(characters,"remote_index",side_effect=OSError("offline")):
        try:characters.update("lily",True)
        except OSError:pass
        else:raise AssertionError("Offline fixture")
    assert characters.root("cartethyia").is_dir()
    broken=Path(tmp.name)/"broken.petpack";broken.write_bytes(b"truncated release fixture")
    import zipfile
    try:characters.install(broken)
    except zipfile.BadZipFile:pass
    else:raise AssertionError("Broken pack accepted")
    result=dict(sevenRoles=True,private2KPreview=True,sourceIs2048Stacked=True,masterExportSHA256=characters.digest(temp),desktopHD=True,returnStandard=True,recentThree=True,pendingLilyPreferencesRetained=True,explicitStayOnCartethyia=True,offlineFallback=True,brokenArchivePreservesInstall=True)
    out.write_text(json.dumps(result,indent=2),encoding="utf8");print(json.dumps(result))
finally:
    o.shutdown()
