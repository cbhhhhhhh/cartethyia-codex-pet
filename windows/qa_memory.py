"""Exercise a full process restart and the installed history dialog with two synthetic profiles."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

app = Path(sys.argv[1]).resolve()
output = Path(sys.argv[2]).resolve()
if len(sys.argv) == 3:
    with tempfile.TemporaryDirectory(prefix="cart-memory-") as tmp:
        env = dict(os.environ, LOCALAPPDATA=tmp, CODEX_HOME=str(Path(tmp) / "codex"))
        for phase in ("write", "restart"):
            subprocess.run(
                [app / "runtime/python.exe", "-X", "utf8", "-B", __file__, app, output, phase],
                env=env,
                check=True,
                timeout=70,
            )
    sys.exit(0)

sys.path[:0] = [str(app / "windows"), str(app / "src")]
from app import QApplication, Companion, QLocalServer, QIcon
from common import ROOT, read
from transport import name
from dialogue import gallery
from PySide6.QtCore import QEvent, QPointF, QRect, Qt, QTimer
from PySide6.QtGui import QMouseEvent
import app as desktop
from PySide6.QtWidgets import QMessageBox, QPushButton, QMenu


class Chat(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.contexts.append([m["content"] for m in payload["messages"] if m["role"] == "user"])
        self.server.models.append(payload["model"])
        answer = json.dumps(dict(text="记下了。", emotion="happy", action="idle"), ensure_ascii=False)
        delta = {"choices": [{"delta": {"content": answer}}]}
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(b"data: " + json.dumps(delta).encode() + b"\n\ndata: [DONE]\n\n")


q = QApplication([])
q.setQuitOnLastWindowClosed(False)
q.setWindowIcon(QIcon(str(ROOT / "art/cartethyia.ico")))
http = ThreadingHTTPServer(("127.0.0.1", 0), Chat)
http.contexts = []
http.models = []
threading.Thread(target=http.serve_forever, daemon=True).start()


def profile(label):
    sock = QLocalServer()
    sock.setSocketOptions(QLocalServer.UserAccessOption)
    assert sock.listen(name(label))
    owner = Companion(label, sock)
    owner.tick.stop()
    owner.work.timer.stop()
    owner.setting("chatSource", "api")
    owner.setting("apiURL", f"http://127.0.0.1:{http.server_port}/v1")
    owner.setting("apiModel", "synthetic-memory")
    owner.setting("localTime", False)
    owner.setting("blockedWords", "")
    return owner


def say(owner, text, surface=None, image=None):
    if surface is None:
        owner.chat(text, image)
    else:
        if surface is owner.pet:
            owner.pet_click()
        else:
            point = surface.rect().center()
            press = QMouseEvent(QEvent.MouseButtonPress, QPointF(point), QPointF(surface.mapToGlobal(point)),
                                Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
            QApplication.sendEvent(surface, press)
            release=QMouseEvent(QEvent.MouseButtonRelease,QPointF(point),QPointF(surface.mapToGlobal(point)),Qt.LeftButton,Qt.NoButton,Qt.NoModifier)
            QApplication.sendEvent(surface, release)
            # One press is deferred until the system double-click interval has expired.
            deadline=time.monotonic()+QApplication.doubleClickInterval()/1000+1.
            while time.monotonic()<deadline and (owner.card_pet is not surface or owner.card.mode!="input"):
                q.processEvents()
                time.sleep(.005)
        assert owner.card_pet is surface and owner.card.mode == "input"
        owner.card.input.setText(text)
        owner.card.input.returnPressed.emit()
    deadline = time.monotonic() + 5
    while owner.cancel is not None and time.monotonic() < deadline:
        q.processEvents()
        time.sleep(0.006)
    assert owner.history[-1]["user"] == text and owner.card.body.text() == "记下了。"


a, b = profile("qa-memory-a"), profile("qa-memory-b")
try:
    assert a.tray.isVisible() and not a.tray.icon().isNull()
    assert a.config["rounds"] == 10
    if sys.argv[3] == "write":
        a.setting("persona", "合成铅笔伙伴")
        a.setting("size", 152)
        a.mapping("review", "jumping")
        with patch.object(desktop, "foreground", return_value=(QRect(90, 70, 720, 520), False, None)):
            a.setting("placement", "both")
            assert a.pet.isVisible() and a.copy.isVisible()
            say(a, "合成标记00", a.pet)
            say(a, "合成标记01", a.copy)
            assert http.contexts[-1] == ["合成标记00", "合成标记01"]
            assert [r["user"] for r in read(a.role_folder / "history.json", [])] == http.contexts[-1]
            a.setting("placement", "desktop")
        for i in range(2, 12):
            say(a, f"合成标记{i:02d}")
        a.perform("提裙行骑士礼", False)
        a.select_role("lily")
        lily_picture = next(iter(gallery(a.role_folder, "lily").values()))["file"]
        say(a, "莉莉保留的合成记录", image=lily_picture)
        assert Path(a.history[-1]["image"]).is_file()
        a.select_role("cartethyia")
        say(b, "另一本合成记录")
        assert len(read(a.role_folder / "memory.json", [])) == 10
    else:
        assert (
            a.config["size"],
            a.config["persona"],
            a.config["rounds"],
            a.config["mapping"]["review"],
        ) == (152, "合成铅笔伙伴", 10, "jumping")
        assert a.interaction["clip"] == "提裙行骑士礼" and len(a.history) == 12
        say(a, "复述上下文")
        assert http.contexts[-1][:-1] == [f"合成标记{i:02d}" for i in range(2, 12)], http.contexts[-1]
        assert b.history[0]["user"] == "另一本合成记录"
        cart_picture = next(iter(gallery(a.role_folder, "cartethyia").values()))["file"]
        say(a, "合成附件待清除", image=cart_picture)
        attachment = Path(a.history[-1]["image"])
        assert attachment.is_file()
        a.history_window()
        clear = next(w for w in a.logwindow.findChildren(QPushButton) if w.text() == "清空聊天与记忆")

        def confirm(choice):
            dialog = q.activeModalWidget()
            assert isinstance(dialog, QMessageBox)
            dialog.button(choice).click()

        QTimer.singleShot(50, lambda: confirm(QMessageBox.No))
        clear.click()
        assert a.history and attachment.is_file()
        QTimer.singleShot(50, lambda: confirm(QMessageBox.Yes))
        clear.click()
        for key, empty in (("history", []), ("memory", []), ("interaction", {})):
            assert read(a.role_folder / (key + ".json"), None) == empty
        assert not attachment.exists()
        a.select_role("lily")
        assert a.history[0]["user"] == "莉莉保留的合成记录"
        assert read(a.role_folder / "memory.json", [])[0]["user"] == "莉莉保留的合成记录"
        assert Path(a.history[0]["image"]).is_file()
        assert read(b.role_folder / "memory.json", [])[0]["user"] == "另一本合成记录"
        b.setting("chatImages", True)
        say(b, "太好了，真开心")
        first = b.history[-1]["picture"]
        assert not first
        say(b, "太好了，真开心")
        assert not b.history[-1]["picture"]
        say(b, "太好了，真开心")
        assert not b.history[-1]["picture"]

        b.setting("whisperSource", "api")
        b.setting("whisperApiModel", "synthetic-gallery")
        menu = QMenu()
        b.fill_menu(menu)
        actions = menu.actions()
        submenu = next(a.menu() for a in actions if a.text() == "配图")
        portraits = {v["title"]: v for v in gallery(b.role_folder, b.config["pack"]).values()}
        selected = set()
        for action in (item for item in submenu.actions() if item.data()):
            before = len(http.contexts)
            portrait = portraits[action.text()]
            action.trigger()
            deadline = time.monotonic() + 5
            while b.cancel is not None and time.monotonic() < deadline:
                q.processEvents()
                time.sleep(0.005)
            assert len(http.contexts) == before + 1 and http.models[-1] == "synthetic-gallery"
            assert portrait["description"] in http.contexts[-1][-1]
            assert b.interaction["picture"] == portrait["id"] and b.card.portrait.isVisible()
            selected.add(portrait["id"])
        assert len(selected) == 10
        result = dict(
            unmarked_chat_remains_text_only=True,
            clicked_gallery_items_with_matching_description_and_whisper_model=len(selected),
            tray_icon_visible=True,
            process_restart=True,
            dual_surfaces_shared_http_context_and_history=True,
            placement_source_for_chat_test="fixture",
            settings_and_last_action_reloaded=True,
            default_context_rounds=10,
            exact_context_after_restart=True,
            history_dialog_confirmed=True,
            cleared_history_memory_and_replay=True,
            other_profile_preserved=True,
            other_character_attachment_and_memory_preserved=True,
            cancel_clear_preserved_history=True,
            confirmed_clear_removed_owned_attachment=True,
        )
        output.write_text(json.dumps(result, indent=2), encoding="utf8")
        print(json.dumps(result))
finally:
    a.shutdown()
    b.shutdown()
    http.shutdown()
    http.server_close()
