"""Use controlled launches in a real installed window. The pointer is never changed."""
import ctypes,os,json,sys,tempfile,time
from ctypes import wintypes as W
from pathlib import Path
a,out=[Path(v).resolve() for v in sys.argv[1:3]]
with tempfile.TemporaryDirectory() as temp:
    os.environ.update(LOCALAPPDATA=temp,CODEX_HOME=str(Path(temp)/"codex"))
    sys.path[:0]=[str(a/"windows"),str(a/"src")]
    from app import QApplication,Companion,QLocalServer
    qt=QApplication([]);qt.setQuitOnLastWindowClosed(False);o=Companion("qa-walls-042",QLocalServer());p=o.pet
    o.config.update(snap=False,roaming=False,randomActions=False,hideFullscreen=False,placement="desktop",lockScreen=True)
    o.work.timer.stop();o.tick.stop();p.show();qt.processEvents()
    A=qt.primaryScreen().availableGeometry();left,top=A.left(),A.top()
    right,bottom=A.right()+1-p.width(),A.bottom()+1-p.height()
    mx,my=(left+right)//2,(top+bottom)//2
    api=ctypes.WinDLL("user32");api.GetWindowRect.argtypes=[W.HWND,ctypes.POINTER(W.RECT)]
    def rect():
        r=W.RECT();assert api.GetWindowRect(int(p.winId()),ctypes.byref(r));return r.left,r.top
    touches=[];p.impacted.connect(touches.append)
    table={}
    for name,(x,y,vx,vy,axis) in dict(left=(left+8,my,-850.,0.,0),right=(right-8,my,850.,0.,0),top=(mx,top+8,0.,-850.,1),bottom=(mx,bottom-8,0.,850.,1)).items():
        p.physics.stop();p.move(x,y);qt.processEvents()
        start=rect()[axis];vel=(vx,vy)[axis];before=len(touches)
        p.fx,p.fy=float(p.x()),float(p.y());p.arena=A
        p.last=time.monotonic();p.velocity=[vx,vy];p.physics.start()
        positions=[start];end=time.monotonic()+.40
        while time.monotonic()<end:
            qt.processEvents();positions.append(rect()[axis]);assert A.contains(p.geometry());time.sleep(.006)
        p.physics.stop()
        assert len(touches)>before and p.velocity[axis]*vel<0
        assert min(positions)<start<max(positions),(name,start,min(positions),max(positions))
        table[name]=dict(contact=True,velocityReversed=True,sampledPhysicalSpan=max(positions)-min(positions))
    p.move(mx,bottom);p.fx,p.fy=mx,bottom;p.arena=A;p.last=time.monotonic();p.velocity=[1.,2.]
    p.physics.start();end=time.monotonic()+.8
    while p.physics.isActive() and time.monotonic()<end:qt.processEvents();time.sleep(.004)
    assert not p.physics.isActive() and p.y()==bottom
    o.config["snap"]=True;p.move(left+8,my);o.save_position(p);assert p.x()==left
    o.config["snap"]=False;p.move(mx,my);o.save_position(p);assert p.x()==mx and p.y()==my
    result=dict(monitor=qt.primaryScreen().name(),input="controlled initial velocities, native layered HWND, real timer",edges=table,landedAndSettled=True,edgeSnap=True,midairPark=True)
    out.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8");print(json.dumps(result));o.shutdown()
