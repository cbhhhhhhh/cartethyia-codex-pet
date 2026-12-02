"""Exercise a completed model turn while an actual Windows handle delays deletion of its cwd."""
import argparse
import contextlib
import ctypes
from ctypes import wintypes
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import uuid
from unittest.mock import patch

parser = argparse.ArgumentParser()
parser.add_argument("install", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--compare-v022", action="store_true", help="Also test the released Windows 0.2.2 provider")
args = parser.parse_args()
root = args.install.resolve()
sys.path.insert(0, str(root / "src"))
import providers

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                               wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
kernel.CreateFileW.restype = wintypes.HANDLE
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
thread_id, turn_id = str(uuid.uuid4()), str(uuid.uuid4())
paths, closers = [], []


class CompletedTurn:
    sent_message = False

    def call(self, method, params):
        return {"thread": {"id": thread_id}} if method == "thread/start" else {"turn": {"id": turn_id}}

    def next_event(self, timeout):
        if not self.sent_message:
            self.sent_message = True
            message = {"type": "agentMessage", "text": '{"text":"纸船收到","emotion":"happy","action":"idle"}'}
            return {"method": "item/completed", "params": {"threadId": thread_id, "turnId": turn_id, "item": message}}
        return {"method": "turn/completed", "params": {"threadId": thread_id,
                                                       "turn": {"id": turn_id, "status": "completed"}}}


@contextlib.contextmanager
def server(cwd, isolate):
    paths.append(Path(cwd))
    # FILE_LIST_DIRECTORY participates in sharing checks. A metadata-only handle can still allow deletion.
    handle = kernel.CreateFileW(cwd, 1, 1 | 2, None, 3, 0x02000000, None)
    assert handle not in (None, ctypes.c_void_p(-1).value)
    try:
        try:
            Path(cwd).rmdir()
        except PermissionError as exc:
            assert exc.winerror == 32
        else:
            raise AssertionError("Directory does not have an active sharing violation")
        yield CompletedTurn()
    finally:
        closer = threading.Timer(.25, lambda: kernel.CloseHandle(handle))
        closers.append(closer)
        closer.start()


def one_reply(module, profile):
    with patch.object(module, "server", server):
        return module.codex_chat(profile, "", [{"role": "system", "content": "合成"},
                                                 {"role": "user", "content": "纸船"}],
                                 threading.Event(), lambda text: None)


with tempfile.TemporaryDirectory(prefix="petplus-provider-test-") as temp:
    profile = Path(temp)
    if args.compare_v022:
        repo = Path(__file__).resolve().parents[1]
        previous = json.loads((repo / "docs/qa/windows-0.2.2/results.json").read_bytes())["build_commit"]
        (profile / "chat.py").write_bytes(subprocess.check_output(["git", "show", previous + ":src/chat.py"], cwd=repo))
        sys.path.insert(0, str(profile))
        source = profile / "providers022.py"
        source.write_bytes(subprocess.check_output(["git", "show", previous + ":src/providers.py"], cwd=repo))
        spec = importlib.util.spec_from_file_location("providers022", source)
        old = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(old)
        try:
            one_reply(old, profile)
        except PermissionError as exc:
            previous_code = exc.winerror
            assert previous_code in (5, 32, 33)
        else:
            raise AssertionError("The original released provider kept the reply while its directory was locked")
        closers[-1].join()
        paths.pop().rmdir()
    for _ in range(4):
        assert one_reply(providers, profile)["text"] == "纸船收到"
    for closer in closers:
        closer.join()
    assert not any(path.exists() for path in paths)

report = dict(locked_working_directories=4, replies_retained=4, directories_removed=4)
if args.compare_v022:
    report.update(previous_windows_build=previous, previous_successful_turn_lost=True, previous_winerror=previous_code)
args.output.write_text(json.dumps(report, indent=2), encoding="utf8")
print(json.dumps(report))
