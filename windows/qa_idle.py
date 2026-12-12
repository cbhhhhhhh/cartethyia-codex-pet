"""Sample a visible installed GUI with no Codex work and exercise native relaunch."""

import ctypes, json, os, subprocess, sys, tempfile, time
from pathlib import Path
from ctypes import wintypes as wt
import psutil

app = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2])
user32 = ctypes.WinDLL("user32", use_last_error=True)


def windows(pid):
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def collect(h, arg):
        owner = wt.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(h):
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(h, buf, len(buf))
            found.append((h, buf.value))
        return True

    user32.EnumWindows(collect, 0)
    return found


def wait(f, seconds=12):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        r = f()
        if r:
            return r
        time.sleep(0.1)
    raise RuntimeError("Windows GUI check timed out")


with tempfile.TemporaryDirectory(prefix="cart-idle-") as d:
    folder = Path(d)
    home = folder / "codex"
    (home / "sessions").mkdir(parents=True)
    env = dict(os.environ, LOCALAPPDATA=d, CODEX_HOME=str(home))
    data = folder / "CartethyiaPet"
    profile = "qa-visible-idle"
    duration_s=int(sys.argv[3]) if len(sys.argv)>3 else 150
    sample_s=30 if duration_s>=3600 else 5
    from qa_session import desktop_status
    cfg=data/"profiles"/profile/"config.json"
    cfg.parent.mkdir(parents=True,exist_ok=True)
    cfg.write_text(json.dumps(dict(randomActions=False,whispers=False,chat=False,notifications=False,placement="desktop",hideFullscreen=False,x=70,y=70)),encoding="utf8")
    launched_at = time.monotonic()
    subprocess.run([app / "Cartethyia.exe", "--profile", profile, "--background"], env=env, check=True)
    lock = data / ("instance-" + profile + ".lock")
    wait(lambda: lock.is_file() and lock.stat().st_size)
    pid = int(lock.read_bytes().splitlines()[0])
    p = psutil.Process(pid)
    try:
        status = data / "profiles" / profile / "status.json"
        wait(lambda: status.is_file() and any(title == "Cartethyia" for _, title in windows(pid)))
        first_window_s = time.monotonic() - launched_at
        cold_peak_mib = p.memory_info().peak_wset / 1048576
        for _ in range(3):
            subprocess.run([app / "Cartethyia.exe", "--profile", profile], env=env, check=True)
        h = wait(lambda: next((h for h, t in windows(pid) if t == "Codex Pet Plus · 设置"), None))
        user32.PostMessageW(h, 0x10, 0, 0)
        assert int(lock.read_bytes().splitlines()[0]) == pid
        time.sleep(4)
        broker=wait(lambda:next((child for child in p.children() if any(Path(a).name=="event_broker.py" for a in child.cmdline())),None))
        samples = []
        start = time.monotonic()
        born=p.create_time();broker_born=broker.create_time()
        for n in range((duration_s+sample_s-1)//sample_s+1):
            time.sleep(max(0, start + min(duration_s+.2,sample_s*n+(.2 if n and sample_s*n>=duration_s else 0)) - time.monotonic()))
            assert p.create_time()==born and broker.create_time()==broker_born and p.is_running() and broker.is_running()
            cpu = p.cpu_times()
            bc=broker.cpu_times()
            v = json.loads(status.read_bytes())
            samples.append(
                dict(
                    elapsed=round(time.monotonic() - start, 3),
                    cpu=cpu.user + cpu.system,
                    rss_mib=round(p.memory_info().rss / 1048576, 2),
                    broker_cpu=bc.user+bc.system,broker_rss_mib=round(broker.memory_info().rss/1048576,2),
                    state=v["state"],visible=any(title=="Cartethyia" for _,title in windows(pid)),
                    locked=desktop_status()["locked"],decoder_count=sum(c.name().lower()=="filmdecode.exe" for c in p.children() if c.is_running()),
                )
            )
        duration = samples[-1]["elapsed"] - samples[0]["elapsed"]
        measured = 100 * (samples[-1]["cpu"] - samples[0]["cpu"]) / duration
        result = dict(
            default_visible=True,all_visible=all(s["visible"] for s in samples),peak_gui_broker_mib=max(s["rss_mib"]+s["broker_rss_mib"] for s in samples),
            startup_to_visible_and_ready_s=round(first_window_s, 3),
            startup_peak_working_set_mib=round(cold_peak_mib, 2),
            same_pid_after_three_launches=True,
            pid=pid,broker_pid=broker.pid,broker_cpu_percent=round(100*(samples[-1]["broker_cpu"]-samples[0]["broker_cpu"])/duration,3),
            broker_rss_peak_mib=max(s["broker_rss_mib"] for s in samples),
            settings_window_opened=True,
            elapsed_s=duration,
            cpu_percent_one_core=round(measured, 3),
            rss_peak_mib=max(x["rss_mib"] for x in samples),
            all_idle=all(x["state"] == "idle" for x in samples),
            samples=samples,
        )
        out.write_text(json.dumps(result, indent=2), encoding="utf8")
        print(json.dumps({k: v for k, v in result.items() if k != "samples"}))
        assert result["all_idle"] and result["all_visible"] and duration>=duration_s and measured+result["broker_cpu_percent"]<2 and result["peak_gui_broker_mib"]<200
    finally:
        subprocess.run(
            [app / "runtime/python.exe", "-X", "utf8", "-B", app / "windows/service.py", "shutdown"],
            env=env,
            check=True,
        )
        p.wait(10)
