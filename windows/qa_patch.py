"""Exercise 0.2.1 widgets using an isolated profile in a Windows graphical session."""
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

with tempfile.TemporaryDirectory() as folder:
    scratch = Path(folder)
    os.environ["LOCALAPPDATA"] = str(scratch)
    os.environ["CODEX_HOME"] = str(scratch / ".codex")
    (scratch / ".codex/sessions").mkdir(parents=True)
    from PySide6.QtCore import QRect
    from PySide6.QtNetwork import QLocalServer
    from PySide6.QtWidgets import QApplication, QMenu, QToolTip
    import app as desktop

    app = QApplication.instance() or QApplication([])
    server = QLocalServer()
    owner = desktop.Companion("test", server)
    owner.work.timer.stop()
    owner.tick.stop()
    observed = []
    try:
        active = QRect(80, 60, 700, 520)
        with patch.object(desktop, "foreground", return_value=(active,False,None)):
            owner.setting("placement","both")
            assert owner.pet.isVisible() and owner.copy.isVisible()
            assert active.contains(owner.copy.geometry())
            owner.setting("placement","codex")
            assert active.contains(owner.pet.geometry()) and not owner.copy.isVisible()
        with patch.object(desktop, "foreground", return_value=(None,True,None)):
            owner.apply_placement()
            assert not owner.pet.isVisible() and not owner.pet.frame.isActive()
            owner.setting("hideFullscreen",True)
            owner.setting("placement","desktop")
            assert not owner.pet.isVisible()
            owner.setting("hideFullscreen",False)
            assert owner.pet.isVisible()
        observed.append("attached, dual, desktop and fullscreen policies")
        menu = QMenu()
        owner.fill_menu(menu)
        gallery = next(sub for sub in menu.findChildren(QMenu) if sub.title()=="配图")
        entry = gallery.actions()[0]
        with patch.object(QToolTip,"showText") as preview:
            gallery.hovered.emit(entry)
            assert "<img" in preview.call_args.args[1] and owner.worker is None
        observed.append("hover requests image preview without a chat request")
        app.processEvents()
        clip = next(iter(owner.pet.clips))
        owner.pet.play(clip)
        owner.pet.repaint()
        assert owner.pet.blend_timer.isActive()
        owner.pet.until = 0
        owner.pet.advance()
        owner.pet.repaint()
        assert owner.pet.drawn_key == owner.config["mapping"]["idle"]
        observed.append("action entry and return blend")
        owner.open_settings()
        owner.setting("blockedWords","")
        owner.setting("budgetUsd",.75)
        config=json.loads(owner.cfgfile.read_text(encoding="utf8"))
        assert config["blockedWords"]=="" and config["budgetUsd"]==.75
        observed.append("settings persist edits including empty words")
        print(json.dumps(observed))
    finally:
        owner.shutdown()
        for widget in app.topLevelWidgets():
            widget.hide()
