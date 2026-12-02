import json
import os
from pathlib import Path
import subprocess
import sys

from PySide6.QtCore import QObject, QTimer
from PySide6.QtNetwork import QLocalSocket
from transport import name


class BrokerClient(QObject):
    def __init__(self, profile, work):
        super().__init__(work)
        self.profile = profile
        self.work = work
        self.process = None
        self.pid = None
        self.socket = QLocalSocket(self)
        self.socket.connected.connect(lambda: self.socket.write(b'{"command":"subscribe"}\n'))
        self.socket.readyRead.connect(self.read)
        self.timer = QTimer(self, interval=500)
        self.timer.timeout.connect(self.ensure)
        self.ensure()
        self.timer.start()

    def ensure(self):
        if self.process is None or self.process.poll() is not None:
            self.pid = None
            self.process = subprocess.Popen([sys.executable, "-X", "utf8", "-B",
                str(Path(__file__).with_name("event_broker.py")), "--parent", str(os.getpid()),
                "--profile", self.profile], creationflags=subprocess.CREATE_NO_WINDOW)
        if self.socket.state() == QLocalSocket.UnconnectedState:
            self.socket.connectToServer(name(self.profile) + "-events")

    def read(self):
        while self.socket.canReadLine():
            msg = json.loads(bytes(self.socket.readLine()))
            if "brokerPid" in msg:
                self.pid = msg["brokerPid"]
            else:
                self.work.accept(msg["event"], origin=msg["origin"])

    def close(self):
        self.timer.stop()
        self.socket.abort()
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(5)
