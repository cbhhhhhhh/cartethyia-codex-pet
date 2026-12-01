"""Play a silent local H.264 clip in a Windows MediaElement and check its real HWND."""
import argparse
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

parser=argparse.ArgumentParser()
parser.add_argument("output",type=Path)
parser.add_argument("--observe-pid",type=int)
args=parser.parse_args()
sys.path.append(str(Path(__file__).resolve().parent))
from qa_session import bind,desktop_status
from placement import front,window_placement,visible,get_pid
user=C.WinDLL("user32")
activate=bind(user,"SetForegroundWindow",W.BOOL,W.HWND)
enum=bind(user,"EnumWindows",W.BOOL,C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM),W.LPARAM)
def wait(test,message,seconds=10):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        value=test()
        if value:return value
        time.sleep(.05)
    raise AssertionError(message)
def pet_visible():
    result=[]
    @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def inspect(hwnd,_):
        pid=W.DWORD()
        get_pid(hwnd,C.byref(pid))
        if pid.value==args.observe_pid:
            title=C.create_unicode_buffer(240)
            user.GetWindowTextW(hwnd,title,len(title))
            cls=C.create_unicode_buffer(128);user.GetClassNameW(hwnd,cls,len(cls))
            if title.value=="Cartethyia" and "QWindowTool" in cls.value: result.append(bool(visible(hwnd)))
        return True
    enum(inspect,0)
    assert len(result)==1
    return result[0]
status=desktop_status()
if args.observe_pid and (status["locked"] or not status["foreground_available"]):
    raise SystemExit("Unlock the Windows console before the foreground test.")
previous=front()
ps=r"""
param([string]$Folder)
Add-Type -AssemblyName PresentationFramework
$w=New-Object Windows.Window
$w.Title='Cartethyia QA local video'
$w.Width=480
$w.Height=300
$w.ShowActivated=$false
$m=New-Object Windows.Controls.MediaElement
$m.LoadedBehavior='Manual'
$m.UnloadedBehavior='Manual'
$m.IsMuted=$true
$m.Source=[uri](Join-Path $Folder 'silent.mp4')
$w.Content=$m
$m.Add_MediaEnded({$m.Position=[TimeSpan]::Zero;$m.Play()})
$timer=New-Object Windows.Threading.DispatcherTimer
$timer.Interval=[TimeSpan]::FromMilliseconds(80)
$script:mode=''
$timer.Add_Tick({
  $command=[IO.File]::ReadAllText((Join-Path $Folder 'command'))
  if ($command -eq 'quit') {$timer.Stop();$m.Stop();$w.Close();return}
  if ($script:mode -ne $command) {
    $script:mode=$command
    $w.WindowState='Normal'
    if ($command -eq 'fullscreen') {
      $w.WindowStyle='None';$w.ResizeMode='NoResize';$w.Left=0;$w.Top=0
      $w.Width=[Windows.SystemParameters]::PrimaryScreenWidth
      $w.Height=[Windows.SystemParameters]::PrimaryScreenHeight
    } else {
      $w.WindowStyle='SingleBorderWindow';$w.ResizeMode='CanResize'
      $w.Left=150;$w.Top=120;$w.Width=480;$w.Height=300
    }
  }
  $handle=(New-Object Windows.Interop.WindowInteropHelper($w)).Handle.ToInt64()
  $row=@{mode=$script:mode;hwnd=$handle;width=$m.NaturalVideoWidth;position=$m.Position.TotalMilliseconds}
  [IO.File]::WriteAllText((Join-Path $Folder 'state'),($row|ConvertTo-Json -Compress))
})
$w.Add_Loaded({$m.Play();$timer.Start()})
$null=$w.ShowDialog()
"""
with tempfile.TemporaryDirectory(prefix="cart-local-video-") as folder:
    area=Path(folder)
    subprocess.run([shutil.which("ffmpeg"),"-loglevel","error","-f","lavfi","-i","testsrc2=size=320x180:rate=12","-t","6","-c:v","libx264","-pix_fmt","yuv420p",str(area/"silent.mp4")],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    script=area/"display.ps1";script.write_text(ps.lstrip(),encoding="utf-8-sig")
    command=area/"command";command.write_text("normal")
    proc=subprocess.Popen(["powershell.exe","-NoProfile","-STA","-File",str(script),str(area)],creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL)
    def read(mode):
        try: doc=json.loads((area/"state").read_text(encoding="utf-8-sig"))
        except (OSError,ValueError):return None
        return doc if doc["mode"]==mode and doc["width"]==320 and doc["position"]>80 else None
    states=[]
    try:
        for mode in ("normal","fullscreen","normal"):
            temp=area/"request.tmp";temp.write_text(mode);temp.replace(command)
            doc=wait(lambda:read(mode),"Windows MediaElement did not decode the local clip",20)
            h=doc["hwnd"]
            if args.observe_pid:
                assert not desktop_status()["locked"]
                if h!=front():
                    user.keybd_event(0x12,0,0,0);user.keybd_event(0x12,0,2,0)
                    activate(h)
                wait(lambda:front()==h,"The local player did not get foreground")
            full=mode=="fullscreen"
            wait(lambda:window_placement(h)[1]==full,"DWM video bounds did not change")
            if args.observe_pid:wait(lambda:pet_visible()!=full,"Installed pet visibility did not follow video")
            states.append(dict(mode=mode,fullscreen=full,media_ms=round(doc["position"]),decoded_width=doc["width"],
                               pet_visible=pet_visible() if args.observe_pid else None))
        report=dict(desktop=status,states=states,installed_pid=args.observe_pid)
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report,indent=2),encoding="utf8")
        print(json.dumps(report),flush=True)
    finally:
        command.write_text("quit")
        try:proc.wait(4)
        except subprocess.TimeoutExpired:
            proc.terminate();proc.wait(4)
        if args.observe_pid and previous and visible(previous):activate(previous)
