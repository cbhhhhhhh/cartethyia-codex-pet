"""Use the installed Qt event handlers and actual menus. Does not move the desktop pointer."""
import json,os,sys,tempfile
from pathlib import Path
install,out=[Path(a).resolve() for a in sys.argv[1:3]]
with tempfile.TemporaryDirectory() as path:
    os.environ.update(LOCALAPPDATA=path,CODEX_HOME=str(Path(path)/"codex"))
    sys.path[:0]=[str(install/"windows"),str(install/"src")]
    from PySide6.QtCore import QEvent,QPoint,QPointF,Qt,QTimer
    from PySide6.QtGui import QMouseEvent,QPixmap,QImage
    from PySide6.QtWidgets import QApplication,QMenu
    from PySide6.QtNetwork import QLocalServer
    from app import Companion
    qt=QApplication([]);qt.setQuitOnLastWindowClosed(False)
    o=Companion("qa-menu-042",QLocalServer())
    o.tick.stop();o.work.timer.stop()
    p=o.pet;p.show();qt.processEvents()
    pos=QPointF(p.rect().center());glob=QPointF(p.mapToGlobal(pos.toPoint()))
    seen=[]
    def take():
        m=qt.activePopupWidget()
        if isinstance(m,QMenu):
            seen.append([e.text() for e in m.actions() if not e.isSeparator()]);m.close()
    def event(tp,b,held):
        qt.sendEvent(p,QMouseEvent(tp,pos,glob,b,held,Qt.NoModifier))
    QTimer.singleShot(120,take);event(QEvent.MouseButtonPress,Qt.RightButton,Qt.RightButton)
    event(QEvent.MouseButtonRelease,Qt.RightButton,Qt.NoButton)
    event(QEvent.MouseButtonPress,Qt.LeftButton,Qt.LeftButton)
    event(QEvent.MouseButtonRelease,Qt.LeftButton,Qt.NoButton)
    event(QEvent.MouseButtonDblClick,Qt.LeftButton,Qt.LeftButton)
    QTimer.singleShot(120,take);event(QEvent.MouseButtonRelease,Qt.LeftButton,Qt.NoButton)
    assert len(seen)==2 and seen[0]==seen[1] and not o.card.isVisible()
    m=QMenu();o.fill_menu(m)
    gallery=next(x for x in m.findChildren(QMenu) if x.title()=="配图")
    serial=o.serial;gallery.popup(QPoint(50,60))
    entries=[x for x in gallery.actions() if x.data()]
    def rgba(pix):
        im=pix.toImage().convertToFormat(QImage.Format_RGBA8888_Premultiplied)
        return bytes(im.constBits())
    for e in entries:
        gallery.setActiveAction(e);qt.processEvents()
        src=QPixmap(e.data()).scaled(180,180,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        assert gallery.preview.isVisible() and rgba(src)==rgba(gallery.preview.pixmap()),(e.text(),gallery.preview.isVisible(),src.size(),gallery.preview.pixmap().size())
    qt.sendEvent(gallery,QEvent(QEvent.Leave));assert not gallery.preview.isVisible()
    assert len(entries)==10 and not o.history and o.serial==serial and o.worker is None
    gallery.close()
    res=dict(eventDelivery="Qt native window handlers in isolated profile",doubleAndRightClickSameMenu=True,commands=seen[0],hoverMatchedImages=len(entries),hiddenOnLeave=True,hoverChatStarts=0)
    out.write_text(json.dumps(res,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(json.dumps(res));o.shutdown()
