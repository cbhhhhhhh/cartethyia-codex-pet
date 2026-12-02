"""Exercise the installed card and the actual loopback Chat Completions stream."""
import json
import os
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import sys
import tempfile
import threading
import time

root=tempfile.TemporaryDirectory(prefix="cart-media-qa-")
os.environ.update(LOCALAPPDATA=root.name,CODEX_HOME=str(Path(root.name)/"codex"))
from app import QApplication,Companion,QLocalServer
from dialogue import gallery
class Chat(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        doc=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.inputs.append(doc["messages"])
        body=json.dumps(dict(text=self.server.phrase,emotion="happy",action="idle"),ensure_ascii=False)
        self.send_response(200);self.send_header("Content-Type","text/event-stream");self.end_headers()
        try:
            for token in body:
                d={"choices":[{"delta":{"content":token}}]}
                self.wfile.write(("data: "+json.dumps(d)+"\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n");self.wfile.flush()
        except OSError:pass
qt=QApplication([]);qt.setQuitOnLastWindowClosed(False)
server=ThreadingHTTPServer(("127.0.0.1",0),Chat)
server.inputs=[];server.phrase=""
threading.Thread(target=server.serve_forever,daemon=True).start()
owner=Companion("media",QLocalServer())
owner.tick.stop();owner.work.timer.stop()
owner.config.update(apiURL=f"http://127.0.0.1:{server.server_port}/v1",chatSource="api",apiModel="fixture",
                    whisperSource="inherit",blockedWords="",randomActions=False,voiceWhisper=True,voiceChat=True)
owner.pet.show()
speech=[];deltas=[]
owner.speak=speech.append
owner.stream.connect(lambda _,line:deltas.append(line))
def finish():
    end=time.monotonic()+10
    while owner.cancel is not None and time.monotonic()<end:
        qt.processEvents();time.sleep(.003)
    assert owner.cancel is None
def say(phrase,prompt="请说句话。",**opts):
    server.phrase=phrase
    owner.chat(prompt,None,**opts)
    finish()
def eligible_key(name,original):
    return next(p for p in original.values() if p["title"]==name)
try:
    images=gallery(owner.role_folder)
    chosen=eligible_key("送你一颗心",images)
    stickers=owner.role_folder/"stickers";stickers.mkdir()
    for n in range(15):
        os.link(chosen["file"],stickers/f"绘本{n:02}.png")
    titles=[p["title"] for p in gallery(owner.role_folder).values()]
    clip="提裙行骑士礼"
    for suffix in (f"[图:送你一颗心][动作:{clip}]",f"[动作:{clip}][图:送你一颗心]"):
        say("一起出发！"+suffix)
        assert owner.history[-1]["picture"]==chosen["id"] and owner.pet.action==clip and owner.card.body.text()=="一起出发！"
    assert all("[图" not in s and "[动" not in s for s in deltas)
    offered=server.inputs[-1][0]["content"]
    assert all(t in offered for t in titles[:20]) and not any(t in offered for t in titles[20:])
    owner.setting("chatImageLimit",0)
    say("给你看。")
    assert all(t in server.inputs[-1][0]["content"] for t in titles)
    assert not owner.card.portrait.isVisible()
    say(f"[动作:{clip}]")
    assert owner.pet.action==clip and not owner.card.isVisible()
    say("你好。[动作:不存在]")
    assert not owner.history[-1].get("clip") and not owner.history[-1].get("picture")
    owner.setting("chatImages",False);owner.setting("chatActions",False)
    say("你好。")
    assert "可选配图" not in server.inputs[-1][0]["content"] and "可选动作" not in server.inputs[-1][0]["content"]
    owner.card.close_card()
    owner.config.update(whispers=True,whisperImages=True,minutes=5,quietStart=0,quietEnd=0,focus=False,muted=False)
    owner.work.last=dict(state="working",thread="synthetic",turn="one",task="折纸",progress="",tool="",since=time.monotonic())
    owner.state(owner.work.last)
    owner.last_whisper=time.monotonic()-400
    server.phrase="陪你一会儿。"
    owner.periodic();finish()
    identifier=owner.interaction["picture"]
    got=gallery(owner.role_folder)[identifier]
    instruction=server.inputs[-1][-1]["content"]
    assert got["title"] in instruction and got["description"] in instruction and "不要猜测任务内容" in instruction
    assert owner.card.portrait.isVisible() and owner.pet.action in owner.pet.behavior["whisper"]
    owner.pet.until=0;owner.pet.advance()
    assert owner.pet.action in owner.pet.behavior["work"]["working"]["clips"]
    owner.card.close_card()
    owner.config["whisperImages"]=False
    say("轻轻说一句。","",whisper=True,mode="whisper")
    assert "这句话会配" not in server.inputs[-1][-1]["content"] and not owner.card.portrait.isVisible()
    say("就是这一张。","",whisper=True,picture=chosen["id"])
    assert chosen["description"] in server.inputs[-1][-1]["content"] and owner.card.portrait.isVisible()
    owner.card.close_card()
    owner.sleep_toggle();owner.pet.until=0;owner.pet.advance()
    pose=owner.pet.action
    before=len(speech)
    say("唔……","",whisper=True,mode="dream")
    assert owner.pet.action==pose and not owner.card.portrait.isVisible() and len(speech)==before
    result=dict(both_marker_orders=True,stream_partial_markers=0,default_offered_titles=20,unlimited_offered_titles=len(titles),
                action_only_without_card=True,unknown_action_ignored=True,independent_controls=True,working_whisper_preselected=True,
                work_pose_resumed=True,right_click_forced_bypasses_automatic_switch=True,dream_kept_sleep_pose_and_silence=True)
    Path(sys.argv[1]).write_text(json.dumps(result,indent=2),encoding="utf8");print(json.dumps(result))
finally:
    owner.shutdown();server.shutdown();server.server_close()
