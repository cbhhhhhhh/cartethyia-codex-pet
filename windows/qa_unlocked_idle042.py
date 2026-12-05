"""Passively sample an unobscured installed character on the user's unlocked monitor.

This diagnostic never moves the real cursor and never reads another window's
contents. If Windows locks again or the pet is obscured, restart the interval.
"""
import argparse,ctypes,datetime,json,os,subprocess,sys,tempfile,time
from pathlib import Path
import psutil,win32gui,win32process
from qa_session import desktop_status
parser=argparse.ArgumentParser()
parser.add_argument("install",type=Path);parser.add_argument("output",type=Path)
parser.add_argument("--seconds",type=int,default=90)
args=parser.parse_args();app=args.install.resolve();duration=args.seconds
ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
def unlocked():
    s=desktop_status();return s["active"] and not s["locked"] and s["foreground_available"]
while not unlocked():time.sleep(1)
with tempfile.TemporaryDirectory(prefix="pet-visible-proof-") as tmp:
    root=Path(tmp);data=root/"CartethyiaPet";pro="qa-unlocked-idle"
    home=root/"codex";(home/"sessions").mkdir(parents=True)
    env=dict(os.environ,LOCALAPPDATA=str(root),CODEX_HOME=str(home))
    cfg=data/"profiles"/pro/"config.json";cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps(dict(randomActions=False,whispers=False,chat=False,notifications=False,
                                  placement="desktop",hideFullscreen=False,x=22,y=500,size=136)),encoding="utf8")
    exe=app/"Cartethyia.exe"
    subprocess.run([exe,"--profile",pro,"--background"],env=env,check=True)
    try:
        deadline=time.monotonic()+40
        while True:
            try:
                g=psutil.Process(int((data/("instance-"+pro+".lock")).read_bytes().splitlines()[0]))
                b=next(k for k in g.children() if "event_broker.py" in [Path(a).name for a in k.cmdline()])
                break
            except (OSError,psutil.Error,ValueError,IndexError,StopIteration):
                if time.monotonic()>deadline:raise
                time.sleep(.15)
        def uncovered():
            windows=[]
            win32gui.EnumWindows(lambda h,_:windows.append(h) if win32process.GetWindowThreadProcessId(h)[1]==g.pid and win32gui.GetWindowText(h)=="Cartethyia" and win32gui.IsWindowVisible(h) else None,None)
            for h in windows:
                l,t,r,b=win32gui.GetWindowRect(h)
                if win32gui.WindowFromPoint(((r+l)//2,(b+t)//2))==h:return True
            return False
        origin=(g.create_time(),b.create_time())
        points=[]
        while True:
            if not unlocked() or not uncovered():
                points.clear();time.sleep(.6);continue
            assert (g.create_time(),b.create_time())==origin
            if not (cfg.parent/"status.json").is_file():
                if time.monotonic()>deadline:raise TimeoutError("Installed idle GUI did not publish its heartbeat")
                time.sleep(.12);continue
            info=json.loads((cfg.parent/"status.json").read_bytes())
            assert info["state"]=="idle"
            times=[sum(p.cpu_times()[:2]) for p in (g,b)]
            points.append((time.monotonic(),sum(times),sum(p.memory_info().rss for p in (g,b))/1048576))
            dt=points[-1][0]-points[0][0]
            if dt>=duration:break
            time.sleep(1.2)
        result=dict(seconds=round(dt,3),unlockedAndBodyHWNDUnderPointEverySample=True,samples=len(points),
                    pids=[g.pid,b.pid],combinedCPUPercentOneCore=round(100*(points[-1][1]-points[0][1])/dt,3),
                    combinedPeakMiB=round(max(i[2] for i in points),2),display="physical",finished=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
        args.output.parent.mkdir(exist_ok=True,parents=True)
        args.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
        assert result["combinedCPUPercentOneCore"]<2 and result["combinedPeakMiB"]<200
        print(json.dumps(result))
    finally:
        subprocess.run([app/"runtime/python.exe","-X","utf8","-B",app/"windows/service.py","shutdown"],env=env,check=True)
        if "g" in locals():g.wait(12)
