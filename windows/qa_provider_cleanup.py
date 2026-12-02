"""Hold the model request directory open using a Windows share mode that delays deletion."""
import ctypes
from ctypes import wintypes as W
import json
import sys
import threading
from pathlib import Path
from unittest.mock import patch

root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/"src"))
from providers import codex_chat
kernel=ctypes.WinDLL("kernel32",use_last_error=True)
kernel.CreateFileW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,W.LPVOID,W.DWORD,W.DWORD,W.HANDLE]
kernel.CreateFileW.restype=W.HANDLE
kernel.CloseHandle.argtypes=[W.HANDLE]
import contextlib,tempfile,uuid
tid,turn=str(uuid.uuid4()),str(uuid.uuid4())
paths=[]
class Rpc:
    def call(self,method,params):
        return {"thread":{"id":tid}} if method=="thread/start" else {"turn":{"id":turn}}
    def next_event(self,timeout):
        if not hasattr(self,"sent"):
            self.sent=True
            return {"method":"item/completed","params":{"threadId":tid,"turnId":turn,"item":{"type":"agentMessage","text":'{"text":"纸船收到","emotion":"happy","action":"idle"}'}}}
        return {"method":"turn/completed","params":{"threadId":tid,"turn":{"id":turn,"status":"completed"}}}
@contextlib.contextmanager
def server(cwd,isolate):
    paths.append(Path(cwd))
    handle=kernel.CreateFileW(cwd,0,1|2,None,3,0x02000000,None)
    assert handle not in (None,ctypes.c_void_p(-1).value)
    try: yield Rpc()
    finally: threading.Timer(.25,lambda:kernel.CloseHandle(handle)).start()
with tempfile.TemporaryDirectory() as tmp, patch("providers.server",server):
    for _ in range(4):
        result=codex_chat(Path(tmp),"",[{"role":"system","content":"合成"},{"role":"user","content":"纸船"}],threading.Event(),lambda x:None)
        assert result["text"]=="纸船收到"
assert not any(p.exists() for p in paths)
report=dict(locked_working_directories=4,replies_retained=4,directories_removed=4)
Path(sys.argv[2]).write_text(json.dumps(report,indent=2),encoding="utf8")
print(json.dumps(report))
