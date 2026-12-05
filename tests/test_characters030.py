import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
import characters as chars
from dialogue import action_request, gallery
from providers import route

class Packs(unittest.TestCase):
    def setUp(self):
        private=tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        env=patch.dict(os.environ,{"PET_PLUS_HOME":private.name,"CODEX_HOME":str(Path(private.name)/"codex")})
        env.start()
        self.addCleanup(env.stop)

    def test_bundled_parity(self):
        inventories=[]
        for role in ("cartethyia","lily"):
            root=chars.root(role)
            manifest=chars.validate(root)
            clips=chars.read(root/"pet-plus.json")["clips"]
            images=gallery(root,role)
            cues=chars.read(root/"behavior.json")["cues"]
            self.assertEqual(manifest["version"],"1.2.1")
            self.assertEqual(set(chars.read(root/"motion/rig.json")["actions"]),set(clips)|{"@"+n for n in ("idle","running-right","running-left","waving","jumping","failed","waiting","running","review")}|{"@"+n for n in chars.read(ROOT/"art/motion/system.json")})
            self.assertEqual((len(clips),len(images)),(109,10))
            self.assertEqual(len({chars.digest(root/v["file"]) for v in clips.values()}),109)
            self.assertEqual(len({chars.digest(Path(v["file"])) for v in images.values()}),10)
            self.assertGreaterEqual(len(cues),32)
            self.assertGreaterEqual(sum(bool(c.get("pictures")) for c in cues.values()),14)
            self.assertTrue(all((root/"display"/f"{r}-{i}.webp").is_file() for r,n in enumerate((6,8,8,4,5,8,6,6,6,8,8)) for i in range(n)))
            self.assertIn(action_request("请给我行个礼",list(clips),"",role),clips)
            inventories.append({chars.digest(root/v["file"]) for v in clips.values()})
        self.assertFalse(inventories[0]&inventories[1])

    def test_articulated_pack_rejects_missing_layers_or_a_wrong_atlas_rectangle(self):
        source=chars.bundled()/"cartethyia"
        manifest=chars.metadata(source)
        clips=chars.read(source/"pet-plus.json")["clips"]
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            shutil.copytree(source/"motion",root/"motion",copy_function=os.link)
            rigfile=root/"motion/rig.json"
            original=chars.read(rigfile)
            for remove_layer in (True,False):
                broken=copy.deepcopy(original)
                if remove_layer:
                    del broken["parts"]["arm1"]
                else:
                    broken["parts"]["head"]["rect"]=[0,0,65000,4]
                chars.put(rigfile,broken)
                with self.assertRaises(ValueError):
                    chars.validate_motion(root,manifest,clips)
            chars.put(rigfile,original)
            chars.validate_motion(root,manifest,clips)

    def test_atomic_updates_retain_profile_and_reject_downgrade(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{"PET_PLUS_HOME":tmp}):
            base=Path(tmp);src=base/"source"
            shutil.copytree(chars.bundled()/"lily",src,copy_function=os.link)
            manifest=chars.metadata(src)
            # Make a small custom pack with one real clip, a picture and a full base sheet.
            manifest.pop("motionFormat",None)
            shutil.rmtree(src/"motion")
            manifest.update(id="tester",actionAliases={},version="1.0.0",cover="portraits/happy-0.png")
            chars.put(src/"character.json",manifest)
            pet=chars.read(src/"pet.json");pet["id"]="tester";chars.put(src/"pet.json",pet)
            chosen=chars.read(src/"repertoire.json")[:1];name=chosen[0]["title"]
            clip=chars.read(src/"pet-plus.json")["clips"][name]
            for f in (src/"clips").glob("*"):
                if f.name!=Path(clip["file"]).name:f.unlink()
            chars.put(src/"repertoire.json",chosen);chars.put(src/"pet-plus.json",dict(clips={name:clip}))
            chars.put(src/"behavior.json",dict(cues={},work={}))
            arc=base/"v1.petpack";chars.export(src,arc)
            import io
            first=dict(id="tester",version="1.0.0",sha256=chars.digest(arc),url=f"https://github.com/{chars.REPO}/releases/download/pack-tester-v1.0.0/tester-1.0.0.petpack")
            with patch("characters.remote_index",return_value=[first]),patch("characters.urlopen",side_effect=lambda *a,**k:io.BytesIO(arc.read_bytes())) as fetch:
                self.assertEqual(chars.update("tester",False)["current"],"")
                fetch.assert_not_called()
                with patch("characters.remote_index",return_value=[dict(first,sha256="0"*64)]),self.assertRaisesRegex(ValueError,"校验失败"):
                    chars.update("tester",True)
                self.assertFalse((chars.root("tester")/chars.META).is_file())
                self.assertTrue(chars.update("tester",True)["updated"])
                self.assertEqual(chars.metadata(chars.root("tester"))["id"],"tester")
            self.assertEqual(chars.install(arc)["id"],"tester")
            self.assertEqual(chars.install(arc)["version"],"1.0.0")
            role=chars.profile_folder(base/"profile","tester");chars.put(role/"memory.json",[{"user":"seed"}])
            manifest.update(version="1.0.1",description="updated");chars.put(src/"character.json",manifest)
            arc2=base/"v2.petpack";chars.export(src,arc2)
            expected=dict(id="tester",version="1.0.1",sha256=chars.digest(arc2),url=f"https://github.com/{chars.REPO}/releases/download/pack-tester-v1.0.1/tester-1.0.1.petpack")
            with patch("characters.remote_index",return_value=[expected]),patch("characters.urlopen",side_effect=lambda *a,**k:io.BytesIO(arc2.read_bytes())) as download:
                self.assertEqual(chars.update("tester",False),dict(current="1.0.0",available="1.0.1",updated=False))
                download.assert_not_called()
                self.assertTrue(chars.update("tester",True)["updated"])
                self.assertEqual(download.call_count,1)
                self.assertFalse(chars.update("tester",True)["updated"])
                self.assertEqual(download.call_count,1)
            self.assertEqual(chars.metadata(chars.root("tester"))["description"],"updated")
            self.assertEqual(chars.read(role/"memory.json"),[{"user":"seed"}])
            with self.assertRaises(ValueError):chars.install(arc)
            with ZipFile(arc2,"a") as z:z.writestr("wrong.json","{}")
            with self.assertRaises(ValueError):chars.install(arc2)
            self.assertEqual(chars.metadata(chars.root("tester"))["version"],"1.0.1")

    def test_profile_upgrade_repeats_without_cloning_memories(self):
        with tempfile.TemporaryDirectory() as td:
            profile=Path(td)/"main";profile.mkdir()
            (profile/"images").mkdir();(profile/"images/p.png").write_bytes(b"private")
            chars.put(profile/"history.json",[{"user":"legacy","image":str(profile/"images/p.png")}])
            cart=chars.profile_folder(profile,"cartethyia");lily=chars.profile_folder(profile,"lily")
            self.assertEqual(Path(chars.read(cart/"history.json")[0]["image"]).read_bytes(),b"private")
            self.assertFalse((lily/"history.json").exists())
            chars.put(cart/"history.json",[]);chars.profile_folder(profile,"cartethyia")
            self.assertEqual(chars.read(cart/"history.json"),[])
            self.assertEqual(len(chars.read(profile/"history.json")),1)

    def test_legacy_codex_role_name_and_private_folder(self):
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{"CODEX_HOME":td,"PET_PLUS_HOME":td}):
            pack=Path(td)/"pets"/"小熊 Demo";pack.mkdir(parents=True)
            self.assertEqual(chars.root("小熊 Demo"),pack)
            self.assertEqual(chars.profile_folder(Path(td)/"profile","小熊 Demo").name,"小熊 Demo")
            with self.assertRaises(ValueError):chars.profile_folder(Path(td)/"profile","../other")

    def test_offline_route_never_opens_a_provider(self):
        for c in ({},{"chatSource":"local"},{"chatSource":"off"},{"chatSource":"local","model":"old.gguf"}):
            for whisper in (True,False):
                with self.assertRaises(ValueError):route(c,whisper)
        self.assertEqual(route({"chatSource":"codex"},False),("codex",""))
        self.assertEqual(route({"chatSource":"api","apiModel":"a","whisperSource":"codex","whisperCodexModel":"b"},True),("codex","b"))

class ConversationIsolation(unittest.TestCase):
    @unittest.skipIf(os.name=="nt", "This case drives the POSIX broker; windows/qa_stream042.py drives the installed Windows GUI and HTTP stream.")
    def test_switch_during_stream_then_return(self):
        calls=[];started=threading.Event();release=threading.Event()
        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append(body["messages"]);last=calls[-1][-1]["content"]
                self.send_response(200);self.send_header("Content-Type","text/event-stream");self.end_headers()
                if last=="slow":started.set();release.wait(8)
                reply=json.dumps(dict(text="收到"+last,action="waving",emotion="happy"),ensure_ascii=False)
                try:
                    for half in [reply[:10],reply[10:]]:
                        self.wfile.write(("data: "+json.dumps({"choices":[{"delta":{"content":half}}]})+"\n\n").encode());self.wfile.flush()
                    self.wfile.write(b"data: [DONE]\n\n")
                except OSError:pass
        server=ThreadingHTTPServer(("127.0.0.1",0),Endpoint)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with tempfile.TemporaryDirectory(prefix="cpp-") as td:
                home=Path(td);profile=home/"profiles/main";profile.mkdir(parents=True)
                chars.put(profile/"history.json",[dict(user="old-cart",assistant="cart-only")])
                env=dict(os.environ,PET_PLUS_HOME=td,CODEX_HOME=str(home/"codex"),PET_FIXTURE_KEY="test")
                exe=os.environ.get("PET_TEST_RESOURCES",str(ROOT/"src"))
                p=subprocess.Popen([sys.executable,"-Bu",str(Path(exe)/"broker.py")],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env)
                events=queue.Queue()
                def reader():
                    for line in p.stdout:
                        events.put(json.loads(line))
                threading.Thread(target=reader,daemon=True).start()
                def send(**msg):p.stdin.write(json.dumps(msg)+"\n");p.stdin.flush()
                def expect(kind,token):
                    end=time.monotonic()+8
                    while time.monotonic()<end:
                        try:e=events.get(timeout=.2)
                        except queue.Empty:continue
                        if e["type"]==kind and e.get("roleToken")==token:return e
                    self.fail("Missing "+kind+" for "+token)
                def select(role,token):
                    send(op="config",config=dict(pack=role,roleToken=token,persona=role+" persona",chat=True,chatSource="api",apiModel="fixture",
                         apiURL=f"http://127.0.0.1:{server.server_port}/v1",apiKeyEnv="PET_FIXTURE_KEY",blockedWords=""))
                    return expect("history",token)["pairs"]
                try:
                    self.assertEqual(select("cartethyia","a")[0]["user"],"old-cart")
                    send(op="chat",text="one");self.assertEqual(expect("reply","a")["text"],"收到one")
                    send(op="chat",text="slow");self.assertTrue(started.wait(5))
                    self.assertEqual(select("lily","b"),[])
                    release.set()
                    send(op="chat",text="two");self.assertEqual(expect("reply","b")["text"],"收到two")
                    self.assertIn("lily persona",calls[-1][0]["content"])
                    self.assertNotIn("old-cart",str(calls[-1]))
                    self.assertEqual([x["user"] for x in select("cartethyia","c")],["old-cart","one"])
                    self.assertEqual([x["user"] for x in select("lily","d")],["two"])
                finally:
                    p.stdin.close();p.wait(timeout=8);p.stdout.close();p.stderr.close()
        finally:
            release.set();server.shutdown();server.server_close()

if __name__=="__main__":unittest.main()
