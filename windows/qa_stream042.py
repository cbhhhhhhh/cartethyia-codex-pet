"""Exercise role boundaries using installed Windows code and a loopback streaming API."""
import json,os,sys,tempfile,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
install,roles,out=[Path(v).resolve() for v in sys.argv[1:4]]
tmp=tempfile.TemporaryDirectory()
os.environ.update(LOCALAPPDATA=tmp.name,CODEX_HOME=str(Path(tmp.name)/"codex"),PET_PLUS_HOME=str(roles),PET_TEST_042="offline-test-value")
sys.path[:0]=[str(install/"windows"),str(install/"src")]
from PySide6.QtWidgets import QApplication
from PySide6.QtNetwork import QLocalServer
from app import Companion
from common import read
import archive
app=QApplication([]);app.setQuitOnLastWindowClosed(False)
o=Companion("qa-separation",QLocalServer())
calls=[]
partial=threading.Event();release=threading.Event()
class Endpoint(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        calls.append(body["messages"])
        text=json.dumps(body["messages"][-1],ensure_ascii=False)
        key="ALPHA_PARTIAL" if "SLOW_ALPHA" in text else "BETA_ONLY"
        self.send_response(200);self.send_header("Content-Type","text/event-stream");self.end_headers()
        def chunk(s):
            self.wfile.write(("data: "+json.dumps({"choices":[{"delta":{"content":s}}]},ensure_ascii=False)+"\n\n").encode());self.wfile.flush()
        try:
            chunk('{"text":"'+key)
            if key=="ALPHA_PARTIAL":partial.set();release.wait(12)
            chunk('","action":"idle","emotion":"calm","picture":""}')
            self.wfile.write(b"data: [DONE]\n\n");self.wfile.flush()
        except OSError:pass
server=ThreadingHTTPServer(("127.0.0.1",0),Endpoint)
threading.Thread(target=server.serve_forever,daemon=True).start()
def spin(test,timeout=12):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
    app.processEvents()
    if test():return
    time.sleep(.012)
 raise AssertionError("timed out awaiting isolated stream")
try:
    o.config.update(chat=True,chatSource="api",apiURL=f"http://127.0.0.1:{server.server_port}/v1",apiModel="fixture",apiKeyEnv="PET_TEST_042",randomActions=False,blockedWords="",chatImages=False,chatActions=False,voiceChat=False)
    o.config["persona"]="ALPHA_PERSONA"
    o.history=[dict(id="alpha-before",user="alpha-only-old",assistant="alpha")]
    o.save_history();a=o.role_folder
    attachment=Path(tmp.name)/"fixture.png"
    attachment.write_bytes((o.pet.cliproot/"posters/idle.png").read_bytes())
    before=(a/"history.json").read_bytes()
    o.chat("SLOW_ALPHA",str(attachment))
    spin(lambda:partial.is_set() and "ALPHA_PARTIAL" in o.partial and o.card.mode=="stream" and "ALPHA_PARTIAL" in o.card.body.text())
    o.select_role("lily");o.config["persona"]="BETA_PERSONA";o.config["blockedWords"]=""
    assert not o.partial and not o.card.isVisible() and not o.pending and "ALPHA" not in o.card.body.text()
    b=o.role_folder
    release.set()
    o.chat("FAST_BETA",None)
    spin(lambda:o.cancel is None)
    assert len(o.history)==1 and o.history[0]["user"]=="FAST_BETA" and o.history[0]["assistant"]=="BETA_ONLY",o.history
    assert "ALPHA_PERSONA" not in str(calls[-1]) and "alpha-only-old" not in str(calls[-1]) and "BETA_PERSONA" in str(calls[-1][0])
    assert not list((b/"images").glob("*"))
    o.select_role("cartethyia");spin(lambda:o.config["persona"]=="ALPHA_PERSONA")
    assert (a/"history.json").read_bytes()==before and o.history[0]["id"]=="alpha-before" and not o.card.isVisible()
    # A role change during a live reducer-owned main turn must retain its work.
    import uuid
    root,turn,child,subturn=[str(uuid.uuid4()) for _ in range(4)]
    def event(thread,t,k,role,**fields):o.work.accept(dict(v=1,thread=thread,turn=t,kind=k,source="synthetic-qa",**fields),origin=dict(role=role,parent=root if role=="child" else ""))
    event(root,turn,"start","root");event(root,turn,"tool","root",tool="shell",call="qa-one")
    o.work.refresh();assert o.pet.state=="working",o.pet.state
    o.select_role("lily")
    event(child,subturn,"start","child");event(child,subturn,"end","child");o.work.refresh()
    assert o.pet.state=="working" and o.work.last["thread"]==root
    o.select_role("cartethyia");assert o.pet.state=="working"
    event(root,turn,"end","root");o.work.refresh()
    assert (root,turn) in o.work.reducer.closed
    result=dict(route="loopback synthetic SSE",partialResponseReceived=True,partialInVisibleBubbleBeforeSwitch=True,staleAlphaDismissed=True,noCrossRoleAttachment=True,independentMemory=True,personaIsolation=True,requests=len(calls),controlledChildCompletionWhileSwitching=True)
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2),encoding="utf8")
    print(json.dumps(result))
finally:
    release.set();server.shutdown();server.server_close();o.shutdown()
