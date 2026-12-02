"""Exercise authored roaming and throwing against adjacent, gapped and attached logical rectangles."""
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
from types import SimpleNamespace

install, output=Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()
sys.path[:0]=[str(install/"windows"),str(install/"src")]
with tempfile.TemporaryDirectory() as folder:
    os.environ.update(LOCALAPPDATA=folder,CODEX_HOME=folder)
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication
    from common import read
    from pet import Pet
    app=QApplication([])
    cfg=read(install/"examples/config.json",{});cfg.update(roaming=True,randomActions=False)
    pet=Pet(cfg);pet.show();app.processEvents()
    left=QRect(0,0,800,600);right=QRect(800,0,900,600)
    above=QRect(0,-600,800,600)
    box=lambda rect: SimpleNamespace(availableGeometry=lambda:rect)
    def screens(*rects):return patch.object(QGuiApplication,"screens",return_value=[box(r) for r in rects])
    pet.move(660,207);pet.facing_right=True
    action=next(n for n,c in pet.clips.items() if c.get("travel") and c.get("travel")!="return")
    with patch.object(pet,"bounds",return_value=left),screens(left,right):
        assert pet.travel_bounds(left)==QRect(0,0,1700,600)
        pet.play(action,"move");assert pet.travel[2]>0
        assert pet.x()+pet.width()+pet.travel[2]>right.left()
        cfg["lockScreen"]=True
        assert pet.travel_bounds(left)==left
        pet.play(action,"move");assert pet.travel[2]<0
        cfg["lockScreen"]=False
        pet.host_rect=QRect(100,80,530,330);assert pet.travel_bounds()==pet.host_rect
        pet.host_rect=None
    with patch.object(pet,"bounds",return_value=left),screens(left,right.translated(3,0)):
        assert pet.travel_bounds(left)==left
    with patch.object(pet,"bounds",return_value=left),screens(left,above):
        assert pet.travel_bounds(left)==QRect(0,-600,800,1200)
    with patch.object(pet,"bounds",return_value=left),screens(left,right.translated(0,400)):
        assert pet.travel_bounds(left)==left
    report=dict(source="installed Pet with controlled logical display rectangles",physical_displays_emulated=True,
        cross_adjacent_when_unlocked=True,locked_roaming_turns_before_edge=True,locked_throw_stays_on_launch_display=True,
        attached_always_uses_host=True,vertical_monitor=True,physical_gap_and_offset_respected=True)
    output.write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps(report))
    pet.close()
