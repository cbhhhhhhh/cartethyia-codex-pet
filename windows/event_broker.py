"""Read the current user's Codex event stores and send attributed events to one GUI."""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sys
import time
from collections import deque

from PySide6.QtCore import QCoreApplication, QObject, QTimer
from PySide6.QtNetwork import QLocalServer
from common import CODEX, DATA, read, write
from events import History, Rollouts
from state import VALID_ID
from transport import name


class Broker(QObject):
    def __init__(self, profile, parent_pid):
        super().__init__()
        kernel = ctypes.windll.kernel32
        kernel.OpenProcess.restype = wintypes.HANDLE
        self.parent_handle = kernel.OpenProcess(0x100000, False, parent_pid)
        if not self.parent_handle:
            raise OSError("GUI process unavailable")
        self.history = History()
        self.rollouts = Rollouts(CODEX / "sessions")
        self.pending = deque(maxlen=2048)
        self.sockets = set()
        self.gui = None
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.UserAccessOption)
        if not self.server.listen(name(profile) + "-events"):
            raise RuntimeError("Event service already running")
        self.server.newConnection.connect(self.connect_clients)
        self.timer = QTimer(self, interval=75)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        QCoreApplication.instance().aboutToQuit.connect(self.close)
        self.profile = profile
        self.health_file = DATA/"profiles"/profile/"events-health.json"
        self.health = read(self.health_file,{})

    def connect_clients(self):
        while self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection()
            self.sockets.add(sock)
            sock.setReadBufferSize(65536)
            sock.readyRead.connect(lambda s=sock: self.receive(s))
            sock.disconnected.connect(lambda s=sock: self.disconnect(s))
            self.receive(sock)

    def disconnect(self, sock):
        self.receive(sock)
        self.sockets.discard(sock)
        if self.gui is sock:
            self.gui = None
        sock.deleteLater()

    def receive(self, sock):
        while sock.canReadLine():
            try:
                event = json.loads(bytes(sock.readLine(65536)))
                if event.get("command") == "subscribe":
                    self.gui = sock
                    sock.write(json.dumps({"brokerPid": os.getpid()}).encode() + b"\n")
                elif event.get("source") == "hook":
                    self.pending.append((time.monotonic() + 3, event))
            except (AttributeError, ValueError):
                continue

    def poll(self):
        if ctypes.windll.kernel32.WaitForSingleObject(wintypes.HANDLE(self.parent_handle), 0) != 258:
            QCoreApplication.quit()
            return
        if not self.gui:
            return
        now = time.monotonic()
        try:
            for source in (self.rollouts, self.history):
                for event in source.poll():
                    self.pending.append((now + 3, event))
            waiting, self.pending = self.pending, deque(maxlen=2048)
            batch = bytearray()
            for deadline, event in waiting:
                tid = event.get("thread", "")
                if not isinstance(tid, str) or not VALID_ID.fullmatch(tid):
                    continue
                origin = self.history.origin(tid, self.rollouts)
                if origin.get("role") == "unknown":
                    if now < deadline:
                        self.pending.append((deadline, event))
                elif origin.get("role") != "pet":
                    wall = int(time.time())
                    old = dict(self.health)
                    self.health["event"] = wall
                    if event.get("source") == "hook":
                        self.health["hook"] = wall
                        if event.get("kind") in ("approval","permission","PermissionRequest"):
                            self.health["approval"] = wall
                    if old != self.health:
                        try: write(self.health_file, self.health)
                        except OSError: pass
                    batch.extend(json.dumps({"event": event, "origin": origin}).encode() + b"\n")
            if batch:
                self.gui.write(bytes(batch))
        except OSError:
            pass

    def close(self):
        self.timer.stop()
        self.rollouts.close()
        for db in (self.history.db, self.history.meta_db):
            if db is not None:
                db.close()
        self.server.close()
        ctypes.windll.kernel32.CloseHandle(wintypes.HANDLE(self.parent_handle))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", required=True)
    parser.add_argument("--parent", required=True, type=int)
    args = parser.parse_args()
    app = QCoreApplication(sys.argv)
    broker = Broker(args.profile, args.parent)
    sys.exit(app.exec())
