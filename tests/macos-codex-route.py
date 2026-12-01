"""Exercise the installed companion through the genuine Codex app-server using only loopback."""
from http.server import ThreadingHTTPServer
from importlib.util import module_from_spec,spec_from_file_location
import json
import os
from pathlib import Path
import sys
import tempfile
import threading

root=Path(__file__).resolve().parents[1]
resources=Path(sys.argv[1])
sys.path.insert(0,str(resources))
from pet_response import answer
from characters import metadata,root as role_root
spec=spec_from_file_location("responses",root/"tests/local-codex.py")
fixture=module_from_spec(spec);spec.loader.exec_module(fixture)
server=ThreadingHTTPServer(("127.0.0.1",0),fixture.Response)
server.requests=[]
threading.Thread(target=server.serve_forever,daemon=True).start()
evidence={}
try:
    with tempfile.TemporaryDirectory(dir="/tmp",prefix="pet-cdx-") as td:
        base=Path(td); codex=base/"codex";codex.mkdir()
        (codex/"config.toml").write_text('model="pet-test"\nmodel_provider="loopback"\n[model_providers.loopback]\nname="Local QA"\nwire_api="responses"\nbase_url="http://127.0.0.1:'+str(server.server_port)+'/v1"\n')
        os.environ.update(CODEX_HOME=str(codex),PET_PLUS_HOME=td)
        for role in ("cartethyia","lily"):
            meta=metadata(role_root(role));profile=base/role;profile.mkdir()
            server.reply=json.dumps(dict(text="你好，我是"+meta["shortName"]+"。",action="waving",emotion="happy"),ensure_ascii=False)
            visible=[]
            cfg=dict(pack=role,chatSource="codex",codexModel="pet-test",persona=meta["persona"],blockedWords="",chatImages=False,chatActions=False)
            reply=answer(base,profile,cfg,[],"你好",False,"",None,"","","",threading.Event(),visible.append)
            assert reply and reply["text"]=="你好，我是"+meta["shortName"]+"。" and reply["route"]=="codex"
            encoded=json.dumps(server.requests[-1],ensure_ascii=False)
            assert meta["persona"] in encoded and "你好" in encoded
            evidence[role]={"correct_persona":True,"structured_reply":True,"streamed":bool(visible)}
        assert len(list((base/"pet-threads").iterdir()))==2
        evidence["ephemeral_companion_threads_marked"]=True
finally:
    server.shutdown();server.server_close()
Path(sys.argv[2]).write_text(json.dumps(evidence,indent=2)+"\n")
print(json.dumps(evidence))
