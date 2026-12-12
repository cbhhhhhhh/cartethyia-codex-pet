"""0.4.3 regressions use synthetic data, isolated roots and offline responses."""

import base64
import copy
import hashlib
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import time
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import characters as c
import distribution as d
import packparts as pp
import reminders
import vault

if sys.platform == "darwin":
    import maintenance as m


class Response(io.BytesIO):
    def __init__(self, data, status=200, content_range=""):
        super().__init__(data)
        self.status = status
        self.headers = {"Content-Range": content_range}


class Isolated(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.base = self.root / "app"
        self.profile = self.base / "profiles/main"
        self.profile.mkdir(parents=True)
        self.codex = self.root / "codex"
        self.codex.mkdir()
        self.builtin = self.root / "shipped"
        self.builtin.mkdir()

        def use(p):
            p.start()
            self.addCleanup(p.stop)

        use(
            patch.dict(
                os.environ,
                PET_PLUS_HOME=str(self.base),
                CODEX_HOME=str(self.codex),
                PET_PLUS_TEST_DISPOSABLE="1",
            )
        )
        use(patch.object(c, "bundled", return_value=self.builtin))
        if sys.platform == "darwin":
            use(patch.object(m, "HOME", self.base))
            use(patch.object(m, "LIB", self.base / "characters"))


class Downloads(Isolated):
    def setUp(self):
        super().setUp()
        self.sample = b"content " * 100000
        self.item = dict(
            url="https://example.invalid/never",
            bytes=len(self.sample),
            sha256=hashlib.sha256(self.sample).hexdigest(),
        )
        self.file = d.file_for(self.item)
        self.file.parent.mkdir(parents=True)

    def test_resume_and_full_fallback(self):
        for resume in [True, False]:
            self.file.write_bytes(self.sample[:137])

            def opener(req, timeout):
                self.assertEqual(req.get_header("Range"), "bytes=137-")
                if resume:
                    return Response(
                        self.sample[137:], 206, f"bytes 137-{len(self.sample) - 1}/{len(self.sample)}"
                    )
                return Response(self.sample)

            self.assertEqual(d.download(self.item, lambda _: None, opener).read_bytes(), self.sample)

    def test_pause_and_cancel(self):
        for command in ("pause", "cancel"):
            self.file.unlink(missing_ok=True)

            def stop(msg):
                self.file.with_suffix(".stop").write_text(command)

            with self.assertRaisesRegex(ValueError, "已暂停|已取消"):
                d.download(self.item, stop, lambda *a, **k: Response(self.sample))
            self.assertEqual(self.file.exists(), command == "pause")
            if self.file.exists():
                self.assertLess(self.file.stat().st_size, len(self.sample))
                self.assertGreater(self.file.stat().st_size, 0)
            self.assertFalse(self.file.with_suffix(".stop").exists())

    def test_interrupted_or_bad_bytes(self):
        for data in [self.sample[:250], b"X" * len(self.sample)]:
            with self.assertRaises(ValueError):
                d.download(self.item, lambda _: None, lambda *a, **kw: Response(data))
            self.assertEqual(self.file.exists(), len(data) < len(self.sample))
        self.file.write_bytes(b"content")
        with self.assertRaisesRegex(ValueError, "范围"):
            d.download(self.item, lambda _: None, lambda *a, **kw: Response(b"bad", 206, "bytes 0-3/4"))
        self.assertEqual(self.file.read_bytes(), b"content")

    def test_out_of_space_and_416(self):
        with patch.object(shutil, "disk_usage", return_value=type("Disk", (), dict(free=1))()):
            with self.assertRaisesRegex(ValueError, "空间"):
                d.download(self.item, lambda _: None, lambda *a, **kw: self.fail("network call"))
        self.file.write_bytes(b"content")

        def opener(req, timeout):
            if req.get_header("Range"):
                raise HTTPError(self.item["url"], 416, "range", {}, None)
            return Response(self.sample)

        self.assertEqual(d.download(self.item, lambda _: None, opener).read_bytes(), self.sample)

    @unittest.skipUnless(sys.platform == "darwin", "Mac release catalogs")
    def test_signed_catalog_and_tampering(self):
        for name in ("index-043.json","index-070.json", "macos.json"):
            p = ROOT / "characters" / name
            signed = Path(str(p) + ".sig").read_bytes().strip()
            book = d.verified(p.read_bytes(), signed)
            with self.assertRaises(ValueError):
                d.verified(p.read_bytes() + b" ", signed)
            with patch.object(d, "PLATFORM", "windows-x64"):
                with self.assertRaises(ValueError):
                    d.verified(p.read_bytes(), signed)
            if name == "macos.json":
                self.assertFalse(d.app_asset(book)["newer"])
                with self.assertRaises(ValueError):
                    d.app_asset(dict(book, version="0.4.2"))
                with self.assertRaises(ValueError):
                    d.app_asset(dict(book, asset=dict(book["asset"], url="https://example.com/other")))
            else:
                self.assertEqual(len(book["characters"]), 7)
                for item in book["characters"]:
                    for which in ("standard", "web", "hd"):
                        self.assertIn("/pack-" + item["id"] + "-v", d.packages(item, which)["url"])

    def test_missing_release_preserves_cache(self):
        file = self.base / "updates/mac.json"
        c.put(file, {"previous": True})
        with patch.object(
            d, "signed", side_effect=HTTPError(self.item["url"], 404, "missing", {}, None)
        ):
            with self.assertRaises(HTTPError):
                d.check_app()
        self.assertEqual(c.read(file), {"previous": True})

    def test_catalog_replacement_same_version(self):
        changed = copy.deepcopy(c.read(d.PIN))
        changed["characters"][0]["components"]["web"]["sha256"] = "4" * 64
        with patch.object(d, "signed", return_value=(changed, {})):
            with self.assertRaisesRegex(ValueError, "同版本"):
                d.catalog(True)
        self.assertFalse((self.base / "updates/roles-070.json").exists())

    def test_reject_dangerous_or_duplicate_zip(self):
        for i, n in enumerate(
            [
                "../x.json",
                "/absolute.json",
                "autorun.sh",
                "scripts/evil.py",
                "folder/.hidden.png",
                "PET.json",
                "link.png",
            ]
        ):
            f = self.root / "bad.petpack"
            with zipfile.ZipFile(f, "w") as z:
                z.writestr("pet.json", b"{}")
                entry = zipfile.ZipInfo(n)
                if n == "link.png":
                    entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                z.writestr(entry, b"junk")
            with self.assertRaises(ValueError):
                pp.extract(f, self.root / str(i))
            self.assertFalse((self.root / "x.json").exists())


class LocalTransfer(Isolated):
    def setUp(self):
        super().setUp()
        self.secret = "DO_NOT_EXPORT_0123456789"
        self.config = dict(
            pack="phrolova",
            rolePreferences=dict(cartethyia=dict(persona="C", rounds=5, mapping={})),
            apiURL="https://example.invalid/?key=" + self.secret,
            apiKeyEnv=self.secret,
            token=self.secret,
            keychain=self.secret,
            apiModel="model-name",
            chat=True,
            chatSource="api",
            whispers=True,
            persona="P",
            rounds=8,
            mapping={"idle": "idle"},
            size=159,
            x=3500,
            y=-100,
            placement="desktop",
            voiceName="device-specific",
            weatherEnabled=True,
            weatherCity="private",
            automaticQuota=True,
        )
        c.put(self.profile / "config.json", self.config)
        self.picture = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/a+QAAAAASUVORK5CYII="
        )
        for r in ("cartethyia", "phrolova"):
            role = self.profile / "characters" / r
            for k in ("images", "stickers"):
                (role / k).mkdir(parents=True)
                (role / k / "sample.png").write_bytes(self.picture)
            for kind in ("memory", "history"):
                c.put(
                    role / (kind + ".json"),
                    [
                        dict(
                            user="test " + r,
                            assistant="reply " + r,
                            id=str(uuid.uuid4()),
                            image=str(role / "images/sample.png"),
                            art=[str(role / "stickers/sample.png")],
                            private=self.secret,
                        )
                    ],
                )
        self.id = reminders.add(self.base, {"text": "test task"})["id"]
        with reminders.db(self.base) as db:
            db.execute("UPDATE reminder SET due=?,thread=?", (time.time() - 86400, self.secret))
        self.output = self.root / "demo.petbackup"
        self.flags = "settings,model,persona,history,memory,images,tasks"

    def test_round_trip_offline_and_missing_role(self):
        before = (self.profile / "config.json").read_bytes()
        summary = vault.export("main", "*", self.flags, self.output)
        self.assertEqual(summary["tasks"], 1)
        self.assertEqual(summary["messages"], 2)
        with zipfile.ZipFile(self.output) as z:
            raw = z.read("snapshot.json").decode()
            self.assertEqual(len(z.namelist()), 3)
            self.assertNotIn(self.secret, raw)
            self.assertNotIn(str(self.root), raw)
        with reminders.db(self.base) as db:
            db.execute("DELETE FROM reminder")
        self.assertEqual(vault.restore(self.output, "restored", True)["added"], 1)
        self.assertEqual(vault.restore(self.output, "restored2", True)["added"], 0)
        self.assertEqual(reminders.pending(self.base), [])
        with self.assertRaises(ValueError):
            vault.restore(self.output, "main", True)
        self.assertEqual(before, (self.profile / "config.json").read_bytes())
        profile = vault.profile("restored")
        cfg = c.read(profile / "config.json")
        self.assertEqual((cfg["pack"], cfg["pendingPackRestore"]), ("cartethyia", "phrolova"))
        self.assertEqual(cfg["rolePreferences"]["phrolova"]["persona"], "P")
        self.assertEqual(cfg["persona"], "C")
        self.assertEqual(cfg["apiModel"], "model-name")
        self.assertFalse(any(cfg[k] for k in ("chat", "whispers", "weatherEnabled", "automaticQuota")))
        self.assertFalse(any(k in cfg for k in ("apiURL", "x", "y", "apiKeyEnv", "voiceName")))
        for r in ("phrolova", "cartethyia"):
            for kind in ("memory", "history"):
                entry = c.read(profile / "characters" / r / (kind + ".json"))[0]
                self.assertEqual(entry["user"], "test " + r)
                for p in (entry["image"], entry["art"][0]):
                    self.assertIn(profile, Path(p).parents)
                    self.assertEqual(Path(p).read_bytes(), self.picture)

    def test_single_role_no_history(self):
        vault.export("main", "cartethyia", "settings,persona,memory", self.output)
        data, files = vault.inspect(self.output)
        self.assertEqual(data["roles"], ["cartethyia"])
        self.assertEqual(data["settings"]["persona"], "C")
        self.assertNotIn("history", data["records"]["cartethyia"])
        self.assertEqual(data["tasks"], [])
        self.assertEqual(files, {})
        self.assertNotIn("image", data["records"]["cartethyia"]["memory"][0])

    def test_tamper_and_traversal(self):
        vault.export("main", "*", self.flags, self.output)
        bad = self.root / "broken.petbackup"
        with zipfile.ZipFile(self.output) as src, zipfile.ZipFile(bad, "w") as dst:
            for name in src.namelist():
                dst.writestr(name, src.read(name) + (b" " if name == "snapshot.json" else b""))
        with self.assertRaises(ValueError):
            vault.restore(bad, "restore")
        self.assertFalse(vault.profile("restore").exists())
        with self.assertRaises(ValueError):
            vault.restore(self.output, "../bad")

    @unittest.skipUnless(sys.platform == "darwin", "Mac service")
    def test_redacted_diagnosis(self):
        c.put(
            self.base / "event-health.json",
            dict(seen=time.time(), hook=False, approval=None, thread=self.secret),
        )
        data = m.main("diagnose", "phrolova")["rows"]
        self.assertIn("请检查", data["插件注册"])
        self.assertEqual(data["审批事件"], "尚未验证")
        self.assertIn("会话记录", data["近期事件"])
        self.assertNotIn(self.secret, json.dumps(data))
        self.assertNotIn(str(self.root), json.dumps(data))

    @unittest.skipUnless(sys.platform == "darwin", "Mac service")
    def test_stale_stage_only_and_cache_boundary(self):
        p = self.base / "characters"
        (p / ".cpp-stage-abcdefgh").mkdir(parents=True)
        custom = p / "custom-art"
        custom.mkdir()
        (custom / "original.png").write_bytes(self.picture)
        m.main("migrate")
        self.assertFalse((p / ".cpp-stage-abcdefgh").exists())
        self.assertTrue((custom / "original.png").exists())
        cache = d.cache_dir()
        cache.mkdir()
        (cache / "other").write_text("user")
        (cache / ("d" * 64 + ".part")).write_text("partial")
        m.main("clean")
        self.assertEqual([p.name for p in cache.iterdir()], ["other"])
        with self.assertRaises(ValueError):
            m.retire(self.root, self.base)
        self.assertTrue(self.profile.exists())
