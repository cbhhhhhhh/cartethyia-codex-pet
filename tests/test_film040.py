"""Movie edition selection, data validation, authenticated playback and rollback."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
import characters
import film_pack
from local_api import LocalStage


class MoviePack(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.pack=self.home/"pets/cartethyia"
        self.pack.mkdir(parents=True)
        self.profile=self.home/"local/profiles/main"
        self.profile.mkdir(parents=True)
        for p in (patch.dict(os.environ,PET_PLUS_HOME=str(self.home/"local"),CODEX_HOME=str(self.home/"codex")),
                  patch.object(characters,"bundled",return_value=self.home/"pets")):
            p.start()
            self.addCleanup(p.stop)

    def test_edition_keeps_history_and_previous_selection(self):
        original=ROOT/"art/pets/cartethyia"
        legacy=self.home/"legacy-pets/cartethyia"
        legacy.parent.mkdir();legacy.symlink_to(original)
        characters.put(self.pack/"character.json",dict(characters.metadata(original),version="2.0.0"))
        (self.pack/"pet.json").write_text("{}")
        previous=characters.base_path("cartethyia")
        characters.put(previous/"current.json",{"version":"1.2.1"})
        path=self.profile/"characters/cartethyia/history.json"
        characters.put(path,[{"user":"只属于这个角色"}])
        data=path.read_bytes()
        self.assertEqual(characters.root("cartethyia"),self.pack)
        self.assertEqual(characters.select_edition("cartethyia",True)["version"],"1.2.1")
        self.assertEqual(characters.root("cartethyia"),legacy)
        self.assertEqual(characters.root("cartethyia",honor_classic=False),self.pack)
        with self.assertRaises(ValueError):
            characters.update("cartethyia",True)
        self.assertEqual(characters.select_edition("cartethyia",False)["version"],"2.0.0")
        self.assertEqual(characters.root("cartethyia"),self.pack)
        self.assertEqual(path.read_bytes(),data)
        self.assertEqual(characters.read(previous/"current.json"),{"version":"1.2.1"})

    def test_video_paths_and_malformed_containers(self):
        for name in ["../a.mov","films/z.avi","films/a.thing.mp4","a.mask","clips/a.mov","films/sub/f.mp4"]:
            with self.assertRaises(ValueError):
                characters.safe_name(name)
        for name in ["films/a.mov","films/a-small.mov","films/a.mask","films/a.mp4"]:
            self.assertEqual(characters.safe_name(name),name)
        p=self.home/"short.mov"
        for data in [b"",b"ftyp",b"\x00\x00\x00\x04moov",b"\x00\x00\x00\x01moov",b"\xff"*256]:
            p.write_bytes(data)
            with self.assertRaises(ValueError):
                film_pack.track(p,True,243)

    def test_private_range_route(self):
        (self.pack/"pet.json").write_text("{}")
        (self.pack/"films").mkdir()
        (self.pack/"films/a.mp4").write_bytes(b"0123456789")
        (self.home/"outside.mp4").write_bytes(b"not media")
        characters.put(self.pack/"pet-plus.json",dict(clips={
            "一段":{"file":"films/a.mp4","film":{}},
            "outside":{"file":"../../outside.mp4","film":{}},
            "legacy":{"file":"films/a.mp4"},
        }))
        stage=LocalStage(self.profile,lambda event:None,lambda:{"pack":"cartethyia"})
        self.addCleanup(stage.close)
        def get(name="一段",part="",auth=True):
            headers={"Authorization":"Bearer "+stage.token} if auth else {}
            if part:
                headers["Range"]=part
            return urlopen(Request(stage.origin+"/v1/film/"+quote(name),headers=headers),timeout=3)
        for span,expected in [("",b"0123456789"),("bytes=1-3",b"123"),("bytes=-2",b"89"),("bytes=8-",b"89")]:
            with get(part=span) as response:
                self.assertEqual(response.status,206 if span else 200)
                self.assertEqual(response.headers["Content-Type"],"video/mp4")
                self.assertEqual(response.read(),expected)
        for kwargs,status in [({"auth":False},403),({"name":"outside"},404),({"name":"legacy"},404),
                              ({"part":"bytes=500-"},416),({"part":"bytes=9-3"},416)]:
            with self.assertRaises(HTTPError) as exc:
                get(**kwargs)
            self.assertEqual(exc.exception.code,status)
            exc.exception.close()

    def test_release_manifests(self):
        if not (ROOT/"characters/index-film.json").exists():
            self.skipTest("Run after packaging the movie edition")
        legacy,modern=[{v["id"]:v for v in characters.read(ROOT/"characters"/file)["characters"]}
                       for file in ("index.json","index-film.json")]
        self.assertEqual(legacy.pop("cartethyia")["version"],"1.2.1")
        self.assertEqual(modern.pop("cartethyia")["version"],"2.0.0")
        self.assertEqual(legacy,modern)

    def test_built_pack(self):
        path=Path(os.getenv("PET_PLUS_TEST_FILM", ROOT/".build/Codex Pet Plus.app/Contents/Resources/pets/cartethyia"))
        if not (path/"films").is_dir():
            self.skipTest("Build an app or supply its installed movie pack")
        self.assertEqual(characters.validate(path)["motionFormat"],2)
        book=characters.read(path/"pet-plus.json")
        states=book["states"]
        self.assertTrue(all(name in states for name in ("idle","sleep","held","land","listen","talk")))
        self.assertEqual(len(set(c["film"]["master"] for c in book["clips"].values())),len(book["clips"]))
        for bad in [dict(exits=[[5,2]]),dict(sustain=[0,10000]),dict(mask="../mask"),dict(native="films/no.mov")]:
            copybook=copy.deepcopy(book)
            next(iter(copybook["clips"].values()))["film"].update(bad)
            with self.assertRaises(ValueError):
                film_pack.validate(path,copybook)
