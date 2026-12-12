"""Movie library, release tracks and offline edition selection."""
import copy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import characters
import film_pack

ED = ROOT / "characters/film/editions"
OPTIONAL = {"lily", "phrolova", "phoebe", "denia", "shorekeeper", "sigrika"}


class Library(unittest.TestCase):
    def test_cards_design_and_legacy_track(self):
        cards = characters.read(ED / "catalog.json")
        self.assertEqual({c["id"] for c in cards}, OPTIONAL)
        old = characters.read(ROOT / "characters/catalog/roles.json")
        self.assertEqual({c["id"] for c in old}, OPTIONAL - {"lily"})
        for c in cards:
            with self.subTest(role=c["id"]):
                self.assertTrue((ROOT / "characters/catalog" / c["cover"]).is_file())
                shows = characters.read(ED / c["id"] / "design.json")["shows"]
                self.assertEqual(len({s["id"] for s in shows}), 12)
                self.assertEqual(len({s["title"] for s in shows}), 12)
                aliases = [a for s in shows for a in s["aliases"]]
                self.assertEqual(len(aliases), len(set(aliases)))
                self.assertTrue(all(len(s["lines"]) == 2 for s in shows))

    def test_independent_bundled_and_downloaded_editions(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, PET_PLUS_HOME=tmp), \
                patch.object(characters, "bundled", return_value=Path(tmp)/"bundled"):
            for role in ("cartethyia", "lily"):
                slot = characters.base_path(role)
                if role == "cartethyia":
                    pack = characters.bundled()/role
                else:
                    pack = slot/"versions/2.0.0"
                    characters.put(slot/"current.json", dict(version="2.0.0"))
                for path, version in [(pack, "2.0.0"), (pack/"classic", "1.2.1")]:
                    characters.put(path/"character.json", dict(schemaVersion=1, id=role, version=version,
                        name=role, nameEN=role, shortName=role, persona=role, description=role,
                        cover="cover.png"))
                    characters.put(path/"pet.json", {})
            history = Path(tmp)/"profiles/main/characters/lily/history.json"
            characters.put(history, [{"user":"Lily only"}])
            characters.select_edition("lily", True)
            self.assertEqual(characters.root("lily"), pack/"classic")
            self.assertEqual(characters.root("lily", honor_classic=False), pack)
            self.assertEqual(characters.root("cartethyia"), characters.bundled()/"cartethyia")
            with self.assertRaisesRegex(ValueError,"经典版"):
                characters.update("lily", False)
            characters.select_edition("lily", False)
            self.assertEqual(characters.root("lily"), pack)
            self.assertEqual(characters.read(history), [{"user":"Lily only"}])

    def test_release_inventory(self):
        index = ROOT / "characters/index-042.json"
        if not index.exists():
            self.skipTest("Build the edition catalog first")
        records = characters.read(index)["characters"]
        self.assertEqual({r["id"] for r in records}, OPTIONAL | {"cartethyia"})
        for rec in records:
            folder = ED / rec["id"]
            self.assertEqual(characters.read(folder/"release.json"), rec)
            self.assertGreater(rec["bytes"], 0)
            self.assertRegex(rec["sha256"], r"^[a-f0-9]{64}$")
            cuts = characters.read(folder/"cuts.json")
            self.assertEqual(len({c["id"] for c in cuts}), 51)
            self.assertEqual(sorted(c["gazeIndex"] for c in cuts if "gazeIndex" in c), list(range(16)))
            self.assertEqual(sum("sustain" in c for c in cuts), 22)
            self.assertEqual(sum("travelFrames" in c for c in cuts), 6)

    def test_strict_dynamic_gaze(self):
        path = Path(os.getenv("PET_PLUS_TEST_FILM", ROOT/".build/Codex Pet Plus.app/Contents/Resources/pets/cartethyia"))
        if not (path/"pet-plus.json").is_file():
            self.skipTest("Build or supply an edition containing dynamic looks")
        variant = characters.metadata(path).get("distribution")
        book = characters.read(path/"pet-plus.json")
        film_pack.validate(path,book,variant)
        idle=book["clips"][book["states"]["idle"]]
        self.assertEqual(tuple(characters.image_size(path/idle["poster"])), (512,512))
        keys = [k for k,v in book["clips"].items() if "gazeIndex" in v["film"]]
        self.assertEqual(len(keys),16)
        for mutation in ("missing","duplicate","boolean","out-of-range","no-hold","manual","bad-target","bad-frame","duplicate-link"):
            with self.subTest(mutation=mutation):
                bad = copy.deepcopy(book)
                spec = bad["clips"][keys[0]]
                cut = spec["film"]
                if mutation == "missing": del cut["gazeIndex"]
                if mutation == "duplicate": cut["gazeIndex"] = bad["clips"][keys[1]]["film"]["gazeIndex"]
                if mutation == "boolean": cut["gazeIndex"] = False
                if mutation == "out-of-range": cut["gazeIndex"] = 16
                if mutation == "no-hold": del cut["sustain"]
                if mutation == "manual": spec["system"] = False
                i = cut.get("gazeIndex",0)
                if mutation == "bad-target": cut["gazeJoins"] = [[5,(i+8)%16,7]]
                if mutation == "bad-frame": cut["gazeJoins"] = [[5,(i+1)%16,900]]
                if mutation == "duplicate-link": cut["gazeJoins"] = [[5,(i+1)%16,7]]*2
                with self.assertRaises(ValueError):
                    film_pack.validate(path,bad,variant)
