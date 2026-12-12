from pathlib import Path
import unittest, sys, tempfile, os, json, uuid
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import bond, characters, vault
from dialogue import Rules

class CompanionTests(unittest.TestCase):
    def test_current_notes_only(self):
        cfg=dict(_notes=[dict(text="violin",expires=110),dict(text="piano",expires=40),dict(text="tomato",expires=0)],blockedWords="tomato",sharedAddress="nickname")
        text=bond.voice(cfg,Rules(cfg),100)
        self.assertIn("nickname",text)
        self.assertIn("violin",text)
        self.assertNotIn("piano",text)
        self.assertNotIn("tomato",text)
        self.assertEqual(bond.recent([{"id":"a"},{"id":"b"}],{"_suppress":["a"]}),[{"id":"b"}])

    def test_traits(self):
        all_roles=list(bond.profiles())
        self.assertEqual(len(all_roles),7)
        for key in ("hue","rhythm","tone","focus","gift"):
            self.assertEqual(len(set(p[key] for p in bond.profiles().values())),7)
        for role in all_roles:
            cfg={"pack":role}
            for i in range(3):
                text=bond.line(cfg,'touch',i,Rules(cfg))
                self.assertTrue(text)
                self.assertFalse(bond.line(cfg,'touch',i,Rules(dict(blockedWords=text[0]))))

    def test_isolated_backup(self):
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,PET_PLUS_HOME=td):
            root=Path(td)
            profile=root/"profiles/main"
            cfg=dict(pack="cartethyia",sharedAddress="User",sharedBio="Bearer private",chat=True)
            characters.put(profile/"config.json",cfg)
            body=dict(met=123,interactions=8,focused=77,together=400,memories=[],forgotten=["abc"],moments=[dict(id="met",at=123)],favorites=[],art=[],recent=[],plays={},mode="natural",pace=1,suggest=False,growing=True)
            characters.put(profile/"companions/cartethyia.json",body)
            archive=root/"test.petbackup"
            vault.export("main","cartethyia","memory,settings",archive)
            vault.restore(archive,"fresh")
            self.assertEqual(characters.read(root/"profiles/fresh/companions/cartethyia.json"),body)
            cfg=characters.read(root/"profiles/fresh/config.json")
            self.assertNotIn('sharedBio',cfg)
            self.assertFalse(cfg['chat'])
            self.assertEqual(cfg['sharedAddress'],'User')
            with self.assertRaises(ValueError):
                bond.clean_book(dict(body,memories=[dict(path='../file')]))
            vault.export("main","cartethyia","settings",archive)
            vault.restore(archive,"clean")
            self.assertFalse((root/"profiles/clean/companions").exists())
