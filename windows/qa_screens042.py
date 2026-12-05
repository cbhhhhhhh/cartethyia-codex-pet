"""Save only the installed widgets with an empty local test profile."""
import json,os,sys,tempfile,time
from pathlib import Path
install,out=map(lambda x:Path(x).resolve(),sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(LOCALAPPDATA=tmp,CODEX_HOME=str(Path(tmp)/"codex"),PET_PLUS_HOME=str(Path(tmp)/"roles"))
    sys.path[:0]=[str(install/"windows"),str(install/"src")]
    from app import QApplication,Companion,QLocalServer,QFontDatabase,QIcon
    from PySide6.QtCore import Qt,QPoint
    from PySide6.QtWidgets import QMenu
    qa=QApplication([]);qa.setQuitOnLastWindowClosed(False)
    QFontDatabase.addApplicationFont(str(install/"art/fonts/LXGWWenKai-Regular.ttf"))
    qa.setWindowIcon(QIcon(str(install/"art/cartethyia.ico")))
    o=Companion("qa-screens-042",QLocalServer())
    o.tick.stop();o.work.timer.stop()
    images=[]
    def grab(w,k):
        end=time.monotonic()+.35
        while time.monotonic()<end:
            qa.processEvents();time.sleep(.01)
        pix=w.grab()
        assert not pix.isNull() and pix.save(str(out/(k+".png")))
        images.append(dict(widget=k,logicalWidth=w.width(),logicalHeight=w.height(),DPR=pix.devicePixelRatio()))
    o.open_settings()
    for i in range(o.settings.tabs.count()):
        o.settings.tabs.setCurrentIndex(i)
        grab(o.settings,"settings-"+str(i+1))
    o.settings.hide()
    o.open_wizard();grab(o.wizard,"welcome");o.wizard.hide()
    o.open_library();l=o.library
    k=o.pet.film.ids["violin"];l.actions.setCurrentText(k)
    # Wait for the actual performance so the gallery screenshot shows a
    # distinct performance pose instead of the legitimate pre-decode poster.
    end=time.monotonic()+9
    while time.monotonic()<end:
        qa.processEvents();time.sleep(.008)
        player=l.preview.player
        if player and player.timeline.shown and player.timeline.shown.request.key==k and player.timeline.shown.frame>=35:break
    assert player.timeline.shown and player.timeline.shown.frame>=35
    grab(l,"cart-violin" if len(sys.argv)>3 else "movie-library")
    for i in range(l.list.count()):
        l.list.setCurrentRow(i);qa.processEvents()
        if not l.local:
            assert l.description.text().strip() and not l.list.item(i).icon().isNull()
            assert not l.preview.pixmap().isNull() and l.title.text().strip()
    l.list.setCurrentRow(next(i for i in range(l.list.count()) if l.list.item(i).data(Qt.UserRole)=="phrolova"))
    grab(l,"download-library")
    l.list.setCurrentRow(next(i for i in range(l.list.count()) if l.list.item(i).data(Qt.UserRole)=="lily"))
    grab(l,"lily-offline")
    o.config["pendingPackRestore"]="lily";l.refresh("lily")
    grab(l,"restore-library")
    if len(sys.argv)>3:
        import characters
        characters.install(Path(sys.argv[3]).resolve())
        o.select_role("lily");l.refresh("lily")
        k=o.pet.film.ids["lily"];l.actions.setCurrentText(k)
        end=time.monotonic()+8
        while time.monotonic()<end:
            qa.processEvents();time.sleep(.008)
            player=l.preview.player
            if player and player.timeline.shown and player.timeline.shown.request.key==k and player.timeline.shown.frame>=35:break
        assert player.timeline.shown and player.timeline.shown.frame>=35
        grab(l,"movie-library")
    l.hide()
    m=QMenu();o.fill_menu(m);m.popup(QPoint(150,150));grab(m,"menu");m.hide()
    (out/"windows.json").write_text(json.dumps(images,indent=2)+"\n",encoding="utf8")
    for w in qa.topLevelWidgets():w.hide()
    o.shutdown()
