"""Executable behavior contract shared with the forthcoming Windows port."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from dialogue import Rules, behavior, eligible_pictures, gallery, reply_media, scene_picture, suggested_pictures, visible_text, work_caption
from pet_response import answer
from state import Reducer
from observe import goal_turn_end,may_have_goal,tool_detail

SPEC = json.loads((ROOT/"tests/fixtures/behavior-0.2.2.json").read_text())


class Behavior022(unittest.TestCase):
    def test_asset_contract(self):
        clips = json.loads((ROOT/"art/performances/pet-plus.json").read_text())["clips"]
        cfg=behavior()
        self.assertEqual(len(clips),109)
        self.assertEqual(set(cfg["work"]),set(SPEC["stages"]))
        pics=gallery(ROOT/"art")
        for entry in cfg["cues"].values():
            self.assertTrue(set(entry.get("pictures",[]))<=set(pics))
        for pool in [cfg[k] for k in ("idle","turn","moves","click","drag","whisper","impacts")]+[g["actions"] for g in cfg["categories"]]+[w["clips"] for w in cfg["work"].values()]:
            self.assertTrue(pool and set(pool)<=set(clips))
        lengths=[]
        for c in clips.values():
            self.assertTrue(all(0<=index<c["frames"] for index in c["timeline"]))
            lengths.append(len(c["timeline"])/c["fps"])
        self.assertEqual((min(lengths),max(lengths)),(SPEC["durations"]["min"],SPEC["durations"]["max"]))
        self.assertGreaterEqual(len(set(lengths)),5)

    def test_picture_action_parser_and_stream(self):
        pictures=list(gallery(ROOT/"art").values())
        for raw,text,picture,action in SPEC["media"]:
            with self.subTest(raw=raw):
                body,pic,clip=reply_media(raw,pictures,["提裙行骑士礼"])
                self.assertEqual((body,(pic or {}).get("id",""),clip),(text,picture,action))
        marker="[动作:提裙行骑士礼][图:送你一颗心]"
        for count in range(len(marker)+1):
            self.assertEqual(visible_text("好的。"+marker[:count]),"好的。")
        self.assertEqual(suggested_pictures(pictures,True,1),pictures[:1])
        self.assertEqual(suggested_pictures(pictures,True,0),pictures)
        self.assertFalse(suggested_pictures(pictures,False,0))

    def test_generation_routes_and_preselection(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            def call(cfg,whisper=False,mode="",forced=""):
                captured=[]
                def stub(*args,**kwargs):
                    captured.append(str(args))
                    return dict(text="我陪你。[动作:提裙行骑士礼][图:送你一颗心]",emotion="happy",action="waving")
                provider={"local":"generate","api":"api_chat","codex":"codex_chat"}[cfg.get("chatSource","local")]
                with patch("pet_response."+provider,side_effect=stub):
                    result=answer(folder,folder,cfg,[],"你好",whisper,mode,None,forced,"","",threading.Event(),lambda _:None)
                return result,captured[0]
            for route in ("local","api","codex"):
                cfg=dict(chatSource=route,model="local",apiModel="api",codexModel="codex",chatImages=True,chatActions=True)
                result,prompt=call(cfg)
                self.assertEqual((result["picture"],result["clip"]),("happy-1","提裙行骑士礼"))
                self.assertIn("送你一颗心",prompt)
                cfg.update(whisperImages=True,_workStage="working")
                result,prompt=call(cfg,True,"auto")
                title=gallery(folder)[result["picture"]]["title"]
                self.assertIn(title,prompt)
                self.assertIn("不要猜测任务内容",prompt)
                self.assertEqual(result["clip"],"")
                result,prompt=call(dict(cfg,whisperImages=False),True,"manual","happy-1")
                self.assertEqual(result["picture"],"happy-1")
                result,prompt=call(dict(cfg,whisperImages=False),True,"manual")
                self.assertFalse(result["picture"])
                result,prompt=call(cfg,True,"dream")
                self.assertFalse(result["picture"] or result["clip"])
                self.assertNotIn("这句话会配",prompt)
                result,prompt=call(dict(cfg,chatImages=False,chatActions=False))
                self.assertFalse(result["picture"] or result["clip"])
                self.assertNotIn("可选配图",prompt)

    def test_goals_keep_intermediate_rounds_quiet(self):
        self.assertEqual(goal_turn_end(None,100),"end")
        for status,outcome in (("active","interim"),("blocked","error"),("paused","abort"),("complete","end"),("budgetLimited","error")):
            self.assertEqual(goal_turn_end(dict(status=status,updatedAt=110),100),outcome)
        self.assertEqual(goal_turn_end(dict(status="blocked",updatedAt=10),100),"end")
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp)
            self.assertFalse(may_have_goal(home,"pending"))
            db=sqlite3.connect(home/"goals_1.sqlite")
            db.execute("CREATE TABLE thread_goals(thread_id TEXT)")
            db.execute("INSERT INTO thread_goals VALUES ('pending')")
            db.commit(); db.close()
            self.assertTrue(may_have_goal(home,"pending"))
            self.assertFalse(may_have_goal(home,"other"))

    def test_tool_caption_does_not_expose_command_arguments(self):
        self.assertEqual(tool_detail("exec_command",{"cmd":"git diff secret-path"}),"我在核对版本记录。")
        self.assertFalse(tool_detail("exec_command",{"cmd":"echo SECRET; git status"}))
        self.assertEqual(tool_detail("read_file",{"path":"/a/b/ticket.md"}),"正在阅读 ticket.md")
        self.assertEqual(tool_detail("update_plan",{}),"")
        r=Reducer(); ids=dict(v=1,thread="11111111-1111-1111-1111-111111111111",turn="22222222-2222-2222-2222-222222222222")
        r.event(dict(ids,kind="plan",task="当前计划"),1)
        r.event(dict(ids,kind="tool",call="x",tool="read_file",detail="正在阅读 ticket.md"),2)
        self.assertEqual(r.snapshot(2)["task"],"正在阅读 ticket.md")
        r.event(dict(ids,kind="result",call="x"),3)
        self.assertEqual(r.snapshot(3)["task"],"当前计划")

    def test_action_only_reply_does_not_invent_a_line(self):
        with tempfile.TemporaryDirectory() as tmp, patch("pet_response.generate",return_value=dict(text="[动作:提裙行骑士礼]",emotion="calm",action="idle")):
            folder=Path(tmp)
            result=answer(folder,folder,{},[],"你好",False,"",None,"","","",threading.Event(),lambda _:None)
            self.assertEqual((result["text"],result["clip"],result["picture"]),("","提裙行骑士礼",""))

    def test_work_result_after_parallel_tools(self):
        r=Reducer(); ids=dict(v=1,thread="11111111-1111-1111-1111-111111111111",turn="22222222-2222-2222-2222-222222222222")
        for k,kind,call in [(0,"start",""),(1,"tool","a"),(2,"tool","b"),(3,"result","a")]:
            r.event(dict(ids,kind=kind,call=call,tool=call),k)
        self.assertEqual(r.snapshot(3)["presentation"],"working")
        r.event(dict(ids,kind="result",call="b"),4)
        self.assertEqual((r.snapshot(4)["state"],r.snapshot(4)["presentation"]),("thinking","review"))
        r.event(dict(ids,kind="plan",task="🪶"*45),5)
        self.assertEqual(work_caption("review",r.snapshot(5)["task"],{}),"🪶"*40+"…")
        r.event(dict(ids,kind="end"),6)
        self.assertEqual(r.snapshot(6.6)["state"],"idle")
        r.event(dict(ids,kind="tool",call="old"),7)
        self.assertEqual(r.snapshot(7)["state"],"idle")
        self.assertNotIn("禁止",work_caption("working","禁止",{ "blockedWords":"禁止"}))
