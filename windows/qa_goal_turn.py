"""Isolated real Codex goal and concurrent tool calls, plus deterministic terminal variants."""
import argparse
import json
import os
from pathlib import Path
import queue
import sys
import tempfile
import time
from unittest.mock import patch
import uuid

parser=argparse.ArgumentParser()
parser.add_argument("install",type=Path)
parser.add_argument("output",type=Path)
args=parser.parse_args()
sys.path[:0]=[str(args.install.resolve()/"windows"),str(args.install.resolve()/"src"),str(Path(__file__).resolve().parent)]
from qa_account import account_home,initialize
from preference import Rpc
from qa_loopback import tool_provider

tool_names=["qa_check_card","qa_check_frame"]
with account_home(offline=True) as (home,empty), tempfile.TemporaryDirectory(prefix="cart-goal-ui-") as local, tool_provider(tool_names) as options:
    os.environ["LOCALAPPDATA"]=local
    (home/"sessions").mkdir()
    from app import QApplication,Companion,QLocalServer
    from observe import may_have_goal
    qt=QApplication([])
    owner=Companion("qa-goal",QLocalServer())
    owner.tick.stop()
    audit=[]
    notices=[]
    owner.work.record=audit.append
    owner.work.notice.connect(lambda *args:notices.append(args))
    rpc=Rpc(options,cwd=empty,internal=False)
    initialize(rpc)
    def pump(delay=.02):
        until=time.monotonic()+delay
        while time.monotonic()<until:
            qt.processEvents()
            time.sleep(.002)
    def wait(check,limit=3):
        end=time.monotonic()+limit
        while time.monotonic()<end:
            pump()
            if check():return
        raise AssertionError("Installed observer did not reach expected state")
    def reply(request):
        rpc.send(dict(id=request,result=dict(success=True,contentItems=[dict(type="inputText",text="OK")])))
    tools=[dict(type="function",name=n,description="Independent read-only synthetic check. Returns OK.",deferLoading=False,
                inputSchema={"type":"object","properties":{},"additionalProperties":False}) for n in tool_names]
    summary={}
    try:
        thread=rpc.call("thread/start",dict(cwd=str(empty),sandbox="read-only",approvalPolicy="never",dynamicTools=tools,
                developerInstructions="Run both preregistered independent checks in parallel, before delivering any final reply. Never update goals. After both return, output only OK."))["thread"]["id"]
        turn=rpc.call("turn/start",dict(threadId=thread,effort="low",input=[dict(type="text",
                 text="In one parallel tool-call batch invoke qa_check_card and qa_check_frame (both {}). Wait for BOTH results and reply OK.")]))["turn"]["id"]
        requests={}
        end=time.monotonic()+60
        while len(requests)<2 and time.monotonic()<end:
            pump()
            try:msg=rpc.next_event(.08)
            except queue.Empty:continue
            if not msg:continue
            if msg.get("method")=="item/tool/call":
                p=msg["params"]
                if p["threadId"]==thread and p["turnId"]==turn and p["tool"] in tool_names:
                    requests[p["tool"]]=msg["id"]
        assert len(requests)==2,"Real Codex did not issue the two tool calls concurrently"
        wait(lambda:(t:=owner.work.reducer.turns.get((thread,turn))) and len(t.tools)>=2,8)
        goal=rpc.call("thread/goal/set",dict(threadId=thread,origin="user",objective="Keep this synthetic window acceptance active until the testing client finishes.",status="active"))["goal"]
        assert goal["status"]=="active" and may_have_goal(home,thread)
        assert rpc.call("thread/goal/get",dict(threadId=thread))["goal"]["status"]=="active"
        reply(requests[tool_names[0]])
        wait(lambda:(t:=owner.work.reducer.turns.get((thread,turn))) and len(t.tools)==1,8)
        assert owner.work.last["state"]=="working"
        reply(requests[tool_names[1]])
        wait(lambda:(thread,turn) in owner.work.reducer.closed,50)
        assert not any(k=="success" and t==thread and u==turn for k,t,u in notices)
        actual=[r["kind"] for r in audit if r.get("source")=="goal-check" and r.get("turn")==turn]
        assert actual and actual[-1] in ("interim","abort"),[(r.get("source"),r.get("kind")) for r in audit if r.get("turn")==turn]
        summary["real"]={"codex_model_provider":"local Responses fixture","tools_concurrently_pending":2,"working_after_first_result":True,"official_goal":"active",
                         "observed_ending":actual[-1],"intermediate_success_notices":0}
        rpc.call("thread/goal/clear",dict(threadId=thread))
        # Stop only an automatically started turn in the disposable fixture.
        current=rpc.call("thread/read",dict(threadId=thread,includeTurns=True))["thread"].get("turns",[])
        for t in current[-1:]:
            if t["status"]=="inProgress":
                rpc.call("turn/interrupt",dict(threadId=thread,turnId=t["id"]))
        controlled={}
        work=owner.work
        with patch("core.may_have_goal",return_value=True),patch.object(work,"official"):
            for state,expected in (("active",None),("complete","success"),("blocked","error"),("paused",None),("unavailable",None)):
                tid,tr=str(uuid.uuid4()),str(uuid.uuid4())
                event=dict(v=1,thread=tid,turn=tr,source="hook")
                work.accept(dict(event,kind="start"),origin={"role":"root"})
                work.accept(dict(event,kind="end"),origin={"role":"root"})
                work.accept(dict(event,kind="end",source="jsonl"),origin={"role":"root"})
                key=("goal",tid,tr,"end")
                if state=="unavailable":
                    e,started,_=work.pending_ends[(tid,tr)]
                    work.pending_ends[(tid,tr)]=(e,started,0)
                    work.refresh()
                else:
                    work.received(key,(True,dict(status=state,updatedAt=time.time())))
                    work.refresh()
                work.received(key,(True,dict(status="complete",updatedAt=time.time())))
                work.refresh()
                hits=[k for k,t,u in notices if t==tid and u==tr]
                assert hits==([expected] if expected else []),(state,hits)
                controlled[state]=hits
        summary["controlled_notices"]=controlled
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(summary,indent=2),encoding="utf8")
        print(json.dumps(summary),flush=True)
    finally:
        rpc.close()
        owner.shutdown()
