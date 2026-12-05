"""Check the installed HWND's translation against the official footfall samples.

Use the real film player in an isolated profile. This test issues manual actions
and reads the handle; actual pointer throws are covered by qa_native_motion.py.
"""
import argparse, bisect, ctypes, json, os, sys, tempfile, time
from ctypes import wintypes as W
from pathlib import Path

ap = argparse.ArgumentParser()
for name in ("install", "roles", "output"):
    ap.add_argument(name, type=Path)
args = ap.parse_args()
appdir, roles = args.install.resolve(), args.roles.resolve()
with tempfile.TemporaryDirectory() as temp:
    os.environ.update(LOCALAPPDATA=temp, CODEX_HOME=str(Path(temp)/"codex"), PET_PLUS_HOME=str(roles))
    sys.path[:0] = [str(appdir/"windows"), str(appdir/"src")]
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QPoint
    from PySide6.QtNetwork import QLocalServer
    from app import Companion
    from pet import film_rect
    import pet

    qt = QApplication([])
    qt.setQuitOnLastWindowClosed(False)
    owner = Companion("qa-travel-042", QLocalServer())
    owner.tick.stop()
    owner.work.timer.stop()
    p = owner.pet
    owner.config.update(randomActions=False, whispers=False, roaming=True, snap=False,
                        asleep=False, hideFullscreen=False, placement="desktop", size=208)
    p.set_size(208)
    class Far:
        @staticmethod
        def pos(): return p.pos()+QPoint(4000, 4000)
    pet.QCursor = Far
    api = ctypes.WinDLL("user32")
    api.GetWindowRect.argtypes = [W.HWND, ctypes.POINTER(W.RECT)]
    def hwnd_x():
        rect=W.RECT()
        assert api.GetWindowRect(int(p.winId()), ctypes.byref(rect))
        return rect.left
    def tick():
        qt.processEvents()
        p.grab()  # Paint the actual widget even while the console is occluded.
        time.sleep(.006)
    rows=[]
    for role in ("cartethyia","lily","phrolova","phoebe","denia","shorekeeper","sigrika"):
        owner.select_role(role,reload=True)
        owner.apply_placement()
        p.show()
        p.state=p.stage="idle"
        p.resume(False)
        until=time.monotonic()+6
        while not p.film.timeline.shown and time.monotonic()<until:tick()
        assert p.film.timeline.shown, (role,p.film.error,p.isVisible())
        for edge in (False,True):
            area=p.travel_bounds()
            # The right edge must select the pack's own opposite walk,
            # even though the exact same rightward clip was requested.
            p.move(area.right()+1-p.width()-3 if edge else area.center().x()-p.width()//2, area.center().y()-p.height()//2)
            tick()
            origin=p.x()
            native_origin=hwnd_x()
            key=p.film.ids["walk"]
            p.play(key,"manual")
            chosen=p.action
            cut=p.clips[chosen]["film"]
            assert cut["facesRight"] != edge and chosen==(p.film.ids[p.clips[key]["film"]["opposite"]] if edge else key)
            points=cut["stride"]
            frames,offsets=zip(*points)
            scale=film_rect(p).height()/1.044/1000*(-1 if edge else 1)
            samples=[]; last=-1; limit=time.monotonic()+18
            while time.monotonic()<limit:
                tick()
                shown=p.film.timeline.shown
                if not shown or shown.request.key!=chosen or shown.frame==last:continue
                last=shown.frame
                i=bisect.bisect_right(frames,last)-1
                if i<0:expected=0.
                elif i+1>=len(points):expected=offsets[-1]
                else:expected=offsets[i]+(offsets[i+1]-offsets[i])*(last-frames[i])/(frames[i+1]-frames[i])
                delta=hwnd_x()-native_origin
                error=abs(delta-round(expected*scale)*p.devicePixelRatioF())
                assert error<=2 and area.left()<=p.x()<=area.right()+1-p.width(),(role,chosen,last,error,delta,origin,p.x())
                samples.append((last,delta,round(error,2)))
                if last>=frames[-1]:break
            assert samples and samples[-1][0]>=frames[-1] and len(samples)>=len(frames) and abs(samples[-1][1])>100,(role,edge,samples[-5:],p.state,p.stage,p.action,p.film.timeline.shown,p.film.timeline.wanted,p.film.error)
            rows.append(dict(role=role,edge=edge,clip=cut["id"],drawnFramesObserved=len(samples),displacementPhysicalPixels=samples[-1][1],maxErrorPhysicalPixels=max(s[2] for s in samples)))
            print(json.dumps(rows[-1]),flush=True)
            p.resume(False)
    args.output.write_text(json.dumps(rows,indent=2)+"\n",encoding="utf8")
    p.hide()
    p.film.close()
