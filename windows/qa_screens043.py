"""Save only the installed widgets with an empty local test profile."""
import json,os,sys,tempfile,time
from pathlib import Path
install,out=map(lambda x:Path(x).resolve(),sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(LOCALAPPDATA=tmp,CODEX_HOME=str(Path(tmp)/"codex"),PET_PLUS_HOME=str(Path(tmp)/"CartethyiaPet"))
    sys.path[:0]=[str(install/"windows"),str(install/"src")]
    from app import QApplication,Companion,QLocalServer,QFontDatabase,QIcon
    from PySide6.QtCore import Qt,QPoint
    from PySide6.QtWidgets import QMenu
    qa=QApplication([]);qa.setQuitOnLastWindowClosed(False)
    QFontDatabase.addApplicationFont(str(install/"art/fonts/LXGWWenKai-Regular.ttf"))
    qa.setWindowIcon(QIcon(str(install/"art/cartethyia.ico")))
    o=Companion("qa-screens-043",QLocalServer())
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
    panel=o.settings.services
    for idx,label in enumerate(['storage','transfer','health']):
        panel.tabs.setCurrentIndex(idx)
        for _ in range(800):
            qa.processEvents();time.sleep(.006)
            if not o.jobs.running:break
        if idx==1:assert panel.profile.count() and panel.role.count()>=2 and panel.export.isEnabled()
        grab(o.settings,label)
    assert panel.report and '审批事件' in panel.report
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
    grab(l,"library")
    for i in range(l.list.count()):
        if not l.list.item(i).data(Qt.UserRole):continue
        l.list.setCurrentRow(i);qa.processEvents()
        if not l.local:
            assert l.description.text().strip() and not l.list.item(i).icon().isNull()
            assert not l.preview.pixmap().isNull() and l.heading.text().strip()
    l.list.setCurrentRow(next(i for i in range(l.list.count()) if l.list.item(i).data(Qt.UserRole)=="phrolova"))
    grab(l,"preview")
    l.sample()
    for _ in range(150):
        qa.processEvents();time.sleep(.01)
        if l.movie.begin:break
    assert l.movie.begin
    grab(l.movie,'offline-recording')
    l.movie.close()
    l.list.setCurrentRow(next(i for i in range(l.list.count()) if l.list.item(i).data(Qt.UserRole)=="lily"))
    grab(l,"lily-offline")
    o.config["pendingPackRestore"]="lily";l.refresh("lily")
    grab(l,"restore-library")
    if len(sys.argv)>3:
        import characters,win_store
        role='phrolova'
        for kind in ('standard','hd','portable'):
            asset=o.jobs.table[role]['components'][kind]
            assert win_store.import_file(Path(sys.argv[3])/asset['file'])==role
        o.jobs.installed(role)
        assert o.config['pack']=='cartethyia'
        l.refresh(role)
        l.activate()
        assert o.config['pack']==role and l.actions.count()==51
        grab(l,"tracks")
        l.quality.click()
        assert o.pet.film.high
        o.select_role('cartethyia')
        assert not o.config['fullResolution']
        o.select_role(role)
        assert o.config['fullResolution'] and o.pet.film.high
        l.quality.click()
    l.hide()
    m=QMenu();o.fill_menu(m);m.popup(QPoint(150,150));grab(m,"menu");m.hide()
    (out/"windows.json").write_text(json.dumps(images,indent=2)+"\n",encoding="utf8")
    for w in qa.topLevelWidgets():w.hide()
    o.shutdown()
