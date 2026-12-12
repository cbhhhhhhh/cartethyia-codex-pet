"""Isolated logged-in Windows app. Only synthetic inputs; no inference or external requests."""
import datetime
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import uuid
from unittest.mock import patch

install,roles,output=[Path(v).resolve() for v in sys.argv[1:4]]
sys.path[:0]=[str(install/'windows'),str(install/'src')]
with tempfile.TemporaryDirectory(prefix='pet-043-events-') as td:
    local=Path(td)
    home=local/'codex'
    os.environ.update(LOCALAPPDATA=td,CODEX_HOME=str(home),PET_PLUS_HOME=str(roles))
    (home/'sessions').mkdir(parents=True)
    from app import QApplication,Companion,QLocalServer
    from PySide6.QtCore import QObject,QEvent
    from common import read
    import win_store
    qt=QApplication([])
    qt.setQuitOnLastWindowClosed(False)
    gui=Companion('timing',QLocalServer())
    p=gui.pet
    gui.config.update(randomActions=False,chat=False,whispers=False,placement='desktop',notifications=False)
    gui.apply_placement()
    p.show()
    paints=[]
    notices=[]
    gui.work.notice.connect(lambda kind,t,u:notices.append((kind,t,u)))
    class Filter(QObject):
        def eventFilter(self,object,event):
            if event.type()==QEvent.Paint:paints.append((p.state,time.monotonic()))
            return False
    filt=Filter()
    p.installEventFilter(filt)
    def pump(secs):
        end=time.monotonic()+secs
        while time.monotonic()<end:
            qt.processEvents()
            time.sleep(.002)
    def wait(condition,timeout=4):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            pump(.006)
            if condition():return
        raise AssertionError((gui.work.last.get('state'),p.state,len(paints)))
    def ident():return str(uuid.uuid4())
    def event(t,u,kind,role='root',**attrs):
        gui.work.accept(dict(v=1,source='controlled',thread=t,turn=u,kind=kind,**attrs),origin=dict(role=role))
    samples={}
    def measure(label,expected,send):
        paints.clear()
        start=time.monotonic()
        send()
        wait(lambda:any(k==expected for k,_ in paints))
        ms=round(1000*(next(ts for k,ts in paints if k==expected)-start),2)
        samples[label]=ms
        assert 0<=ms<1000,(label,ms)
    try:
        wait(lambda:gui.broker.pid)
        pump(.5)
        t,u=ident(),ident()
        measure('start','thinking',lambda:event(t,u,'start'))
        measure('work','working',lambda:event(t,u,'tool',call='1',tool='shell'))
        measure('approval','waiting-for-approval',lambda:event(t,u,'approval',call='1',tool='shell'))
        measure('result','thinking',lambda:event(t,u,'result',call='1',tool='shell'))
        event(t,u,'tool',call='2',tool='shell')
        wait(lambda:p.state=='working')
        gui.select_role('lily')
        for role in ['child','child','pet']:
            a,b=ident(),ident()
            event(a,b,'start',role)
            event(a,b,'end',role)
        event(t,u,'child-stop')
        event(t,u,'stop-attempt')
        event(t,u,'tool',call='3',tool='shell')
        pump(.25)
        assert p.state=='working' and gui.work.last['thread']==t and [m[0] for m in notices]==['waiting-for-approval']
        gui.select_role('cartethyia')
        measure('completionThroughIdle','idle',lambda:event(t,u,'end'))
        event(t,u,'end')
        pump(.08)
        assert len([n for n in notices if n==('success',t,u)])==1
        for mode in ['abort','error']:
            u=ident()
            event(t,u,'start')
            wait(lambda:p.state=='thinking')
            measure(mode+'ThroughIdle','idle',lambda:event(t,u,mode))
        assert not any(n[0]=='success' and n[1]!=t for n in notices)
        assert len([n for n in notices if n[0]=='error'])==1
        assert not read(gui.folder/'events-health.json',{}).get('approval')
        h=win_store.diagnose('cartethyia',gui.folder,True)
        assert h['审批事件'][0]=='尚未验证'
        before=gui.broker.pid
        gui.broker.process.terminate()
        wait(lambda:gui.broker.pid and gui.broker.pid!=before,8)
        gui.sleep_toggle()
        assert gui.config.get('asleep')
        gui.sleep_toggle()
        assert not gui.config.get('asleep')
        doc=dict(input='Controlled events into installed reducer, first native Qt paint for state, not end of clip',
                 latencyMs=samples,childAndChatNotices=0,rootCompletions=1,roleSwitchWhileWorking=True,
                 controlledApprovalNotTreatedAsOfficialHook=True,brokerRecoveredInTestProfile=True,sleepWake=True)
        output.write_text(json.dumps(doc,indent=2),encoding='utf8')
        print(json.dumps(doc))
    finally:gui.shutdown()
