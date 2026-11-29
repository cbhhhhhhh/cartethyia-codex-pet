import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from dialogue import Rules, migrate_words
from pricing import estimate
from usage import Ledger


class PatchRelease(unittest.TestCase):
    def test_edit_or_clear_categories(self):
        cfg = migrate_words({"avoidPlaces":True, "avoidWeather":False, "blockedWords":"泡泡"})
        self.assertEqual(cfg["blockedWords"],"泡泡，地名")
        self.assertFalse(Rules(cfg).allows("北京"))
        cfg["blockedWords"]=""
        self.assertTrue(Rules(migrate_words(cfg)).allows("北京今天下雨"))
        self.assertFalse(Rules(migrate_words({})).allows("今天下雨"))

    def test_prices_and_context(self):
        d=dict(input_tokens=1000,cached_input_tokens=200,output_tokens=100,reasoning_output_tokens=90)
        self.assertAlmostEqual(estimate("gpt-6.2-sol",None,d,d,1),.00262)
        self.assertAlmostEqual(estimate("gpt-6.2-sol","priority",d,d,1),.00524)
        self.assertIsNone(estimate("unknown",None,d,d,1))
        d["input_tokens"]=273000
        self.assertAlmostEqual(estimate("gpt-6.2-sol","standard",d,d,1),(272800*4+200*.2+100*15)/1e6)
        self.assertIsNone(estimate("gpt-6.2-sol",None,d,dict(d,output_tokens=22),1))

    def test_daily_budget_and_task_ownership(self):
        with tempfile.TemporaryDirectory() as tmp:
            l=Ledger(tmp)
            d=dict(input_tokens=1000,cached_input_tokens=200,output_tokens=100,reasoning_output_tokens=90,total_tokens=1100)
            events=[dict(kind="usage",thread=tid,turn=turn,role=role,parent_thread=parent,root_turn=root,
                         total=d,last=d,model="gpt-6.2-sol",stamp=datetime.now().timestamp())
                    for tid,turn,role,parent,root in (("main","1","root","",""),("child","2","child","main","1"))]
            for e in events:l.observe(e);l.observe(e)
            self.assertIn("$0.005240",l.view("main/1")["text"])
            self.assertTrue(l.budget_alert(.005,acknowledge=False))
            l.flush(force=True)
            self.assertTrue(Ledger(tmp).budget_alert(.005,acknowledge=False))
            self.assertTrue(l.budget_alert(.005))
            self.assertFalse(Ledger(tmp).budget_alert(.005))
            yesterday=(datetime.now()-timedelta(days=1)).timestamp()
            l.observe(dict(events[0],thread="previous",stamp=yesterday))
            self.assertEqual(len(l.days),2)
            self.assertFalse(l.budget_alert(0))
