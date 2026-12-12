"""Check installed hook and broker with synthetic Codex session records. No model calls."""
import datetime as dt
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time
import uuid

app=Path(sys.argv[1]).resolve()/"Contents"
output=Path(sys.argv[2])
stats={}
def uid():return str(uuid.uuid4())
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat()
with tempfile.TemporaryDirectory(dir="/tmp",prefix="pet-event-") as td:
    base=Path(td); codex=base/"codex"
    env=dict(os.environ,PET_PLUS_HOME=td,CODEX_HOME=str(codex))
    res=app/"Resources"
    if (res/"index-043.json").is_file():
        subprocess.run([res/"configure-app.sh","--runtime"],env=env,check=True)
        packs=Path(__file__).resolve().parents[1]/"dist/043-packs"
        subprocess.run([res/"pet-python","-B",res/"maintenance.py","import",packs/"lily-2.1.0-mac.petpack"],
                       env=env,stdout=subprocess.DEVNULL,check=True)
    sessions=codex/"sessions"/dt.date.today().strftime("%Y/%m/%d");sessions.mkdir(parents=True)
    root,child=uid(),uid()
    def record(thread,kind,payload):
        with (sessions/("rollout-"+thread+".jsonl")).open("a") as f:
            f.write(json.dumps(dict(timestamp=stamp(),type=kind,payload=payload))+"\n")
    record(root,"session_meta",dict(id=root,source="cli",timestamp=stamp()))
    record(child,"session_meta",dict(id=child,source={"subagent":{"thread_spawn":{"parent_thread_id":root}}},timestamp=stamp()))
    proc=subprocess.Popen([app/"Resources/pet-python","-Bu",app/"Resources/broker.py"],env=env,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    q=queue.Queue();seen=[]
    def pump():
        for line in proc.stdout:q.put((time.monotonic(),json.loads(line)))
    threading.Thread(target=pump,daemon=True).start()
    def await_event(pred):
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            try:t,e=q.get(timeout=.1)
            except queue.Empty:continue
            seen.append(e)
            if pred(e):return t
        raise AssertionError("missing event; recent types "+str([(e['type'],e.get('state')) for e in seen[-12:]]))
    def send(msg):
        proc.stdin.write(json.dumps(msg)+"\n");proc.stdin.flush()
    def hook(name,turn,thread=root):
        start=time.monotonic()
        out=subprocess.run([app/"MacOS/pet-hook"],input=json.dumps(dict(session_id=thread,turn_id=turn,hook_event_name=name,tool_name="read_file",tool_use_id="fixture-call")),
                           env=env,capture_output=True,text=True,check=True)
        assert json.loads(out.stdout)=={}
        return start
    def state(expect):return await_event(lambda e:e["type"]=="status" and e["state"]==expect)
    def latency(key,start,end):
        elapsed=round((end-start)*1000,1);stats[key]=elapsed;assert 0<=elapsed<1000,(key,elapsed)
    try:
        await_event(lambda e:e["type"]=="history")
        send(dict(op="config",config=dict(pack="cartethyia",roleToken="a",chatSource="off",chat=False)))
        await_event(lambda e:e["type"]=="gallery" and e["roleToken"]=="a")
        turn=uid()
        latency("start_thinking_ms",hook("UserPromptSubmit",turn),state("thinking"))
        latency("tool_working_ms",hook("PreToolUse",turn),state("working"))
        count=len(seen)
        hook("SubagentStop",uid(),child)
        record(child,"event_msg",dict(type="task_complete",turn_id=uid()))
        send(dict(op="config",config=dict(pack="lily",roleToken="b",chatSource="off",chat=False)))
        await_event(lambda e:e["type"]=="status" and e.get("turn")==turn and e["state"]=="working" and e["roleToken"]=="b")
        assert not any(e["type"]=="notice" and e.get("state")=="success" for e in seen[count:])
        stats["switch_and_child_stop_preserved_root_work"]=True
        latency("approval_ms",hook("PermissionRequest",turn),state("waiting-for-approval"))
        latency("interrupt_idle_ms",hook("Interrupt",turn),state("idle"))
        for finish in ("error","success"):
            turn=uid();hook("UserPromptSubmit",turn);state("thinking")
            if finish=="success":hook("Stop",turn)
            start=time.monotonic()
            record(root,"event_msg",dict(type="error" if finish=="error" else "task_complete",turn_id=turn))
            t=await_event(lambda e:e["type"]=="notice" and e["state"]==finish)
            latency(finish+"_notice_ms",start,t)
            latency(finish+"_idle_ms",start,state("idle"))
    finally:
        proc.stdin.close();proc.wait(timeout=8);proc.stdout.close();proc.stderr.close()
output.write_text(json.dumps(stats,indent=2)+"\n")
print(json.dumps(stats))
