"""Loopback chat endpoint for the Mac pointer, speech and composer regression tests."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import sys
import time

class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200);self.send_header("Content-Type","text/event-stream");self.end_headers()
        try:
            for part in ('{"text":"我在这里，','慢慢说给我听。","emotion":"happy","action":"waving"}'):
                data={"choices":[{"delta":{"content":part}}]}
                self.wfile.write(("data: "+json.dumps(data)+"\n\n").encode());self.wfile.flush();time.sleep(.2)
            self.wfile.write(b"data: [DONE]\n\n")
        except OSError:pass

s=ThreadingHTTPServer(("127.0.0.1",0),Fixture)
p=Path(sys.argv[1]);p.parent.mkdir(parents=True,exist_ok=True)
p.write_text(json.dumps(dict(chat=True,chatSource="api",whisperSource="inherit",apiURL=f"http://127.0.0.1:{s.server_port}/v1",
                            apiModel="fixture",blockedWords="",characterSchema=1,notifications=False)))
s.serve_forever()
