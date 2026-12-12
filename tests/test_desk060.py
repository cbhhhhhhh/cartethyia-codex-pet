import unittest
import time
import json
import tempfile
from pathlib import Path
from uuid import uuid4
from datetime import datetime,timezone
from state import Reducer
from workdesk import Board,completed_goal,Connections
import remote_snapshot


class Desk(unittest.TestCase):
    def setUp(self):
        self.b=Board()
        self.r=Reducer()
        self.t,self.i,self.other=[str(uuid4()) for _ in range(3)]
    def event(self,what,**kw):
        event=dict(v=1,thread=self.t,turn=self.i,role='root',kind=what,**kw)
        self.r.event(event,10)
        self.b.observe(event,self.r,10)
    def test_partition(self):
        self.event("start")
        self.event("tool",tool="read",call="x")
        self.event("plan",task="one",progress="1/2")
        child=dict(thread=self.other,turn=str(uuid4()),kind="start",root_turn=self.i)
        self.b.child(child,10)
        row=self.b.render(self.r,10)[0]
        self.assertEqual((row["tool"],row["children"],row["progress"]),("read",1,"1/2"))
        self.b.child(dict(child,kind="end"),11)
        self.assertEqual(self.b.render(self.r,11)[0]["state"],"working")
        self.event("end")
        self.event("end",verified=True)
        self.assertEqual(self.b.render(self.r,11)[0]["state"],"ended")
        self.assertIsNone(self.b.render(self.r,11))
    def test_approval(self):
        self.event("approval",call="1",tool="request_user_input",isQuestion=True)
        row=self.b.render(self.r,10)[0]
        self.assertEqual(row["state"],"question")
        self.b.acknowledge([row["id"]])
        self.assertFalse(self.b.render(self.r,10)[0]["unread"])
        self.event("result",call="1")
        self.event("approval",call="2",tool="verify")
        self.assertEqual(self.b.render(self.r,11)[0]["state"],"approval")
        self.event("error")
        self.assertTrue(self.b.render(self.r,12)[0]["unread"])
    def test_parallel(self):
        self.event("start")
        self.t=self.other
        self.event("start")
        self.event("end",verified=True)
        self.assertEqual([r["state"] for r in self.b.render(self.r,10)],["thinking","success"])
        self.r.snapshot(200)
        self.assertEqual({r["state"] for r in self.b.render(self.r,200)},{"success","stale"})
        self.assertTrue(completed_goal(dict(status="complete",updatedAt=40),40))
        self.assertFalse(completed_goal(dict(status="complete",updatedAt=40),50))
        self.assertFalse(completed_goal(dict(status="active",updatedAt=40),40))
    def test_unverified(self):
        self.event("start")
        self.event("interim")
        self.assertEqual(self.b.render(self.r,10),[])
        self.i=str(uuid4())
        self.event("start")
        self.event("abort")
        self.assertEqual(self.b.render(self.r,10)[0]["state"],"aborted")
    def test_remote(self):
        now=time.time()
        self.b.accept("dev",[[self.t,self.i,"working",now-150],["xx","yy","oops",now]],now)
        self.assertEqual(self.b.render(self.r,0)[0]["state"],"stale")
        self.b.accept("dev",None,now)
        self.assertEqual(self.b.render(self.r,0)[0]["state"],"offline")
        self.b.accept("dev",[],now)
        self.assertEqual(self.b.render(self.r,0)[0]["state"],"empty")
        reader=Connections()
        reader.next["dev"]=99
        reader.tick(["-o","dev/xx","a b"],self.b,None,0)
        reader.finish(self.b,("dev",0,[[self.t,self.i,"working",now]]))
        self.assertEqual(self.b.render(self.r,0),[])
    def test_projection(self):
        stamp=datetime.now(timezone.utc).isoformat()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"sample"
            def write(t,**kw):
                with p.open('a') as f:f.write(json.dumps(dict(timestamp=stamp,type=t,payload=kw))+"\n")
            write("session_meta",source="cli",id=self.t)
            write("event_msg",type="task_started",turn_id=self.i)
            write("response_item",type="function_call",call_id="1",name="shell",arguments="PRIVATE")
            row=remote_snapshot.one(p,time.time())
            self.assertEqual(row[:3],[self.t,self.i,"working"])
            self.assertNotIn("PRIVATE",json.dumps(row))
            write("event_msg",type="task_complete",turn_id=self.i)
            write("response_item",type="function_call_output",call_id="1")
            self.assertEqual(remote_snapshot.one(p,time.time())[2],"ended")
            p.write_text(p.read_text().replace('"cli"','{"subagent":{}}'))
            self.assertIsNone(remote_snapshot.one(p,time.time()))
