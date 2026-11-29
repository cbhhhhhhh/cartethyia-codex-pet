"""Exercise the installed Windows widgets, prices and persistence with isolated profiles."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path)
parser.add_argument("--readback", type=Path)
args = parser.parse_args()
scratch = tempfile.TemporaryDirectory(prefix="cart-patch-") if args.readback is None else None
root = Path(scratch.name if scratch else args.readback)
os.environ.update(LOCALAPPDATA=str(root), CODEX_HOME=str(root / "codex"))
(root / "codex/sessions").mkdir(parents=True, exist_ok=True)

from PySide6.QtCore import QEvent, QPoint, QRect, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import QApplication, QFormLayout, QLabel, QMenu
import app as desktop
from dialogue import Rules

app = QApplication([])
app.setQuitOnLastWindowClosed(False)
app.setWindowIcon(QIcon(str(desktop.ROOT / "art/cartethyia.ico")))
server = QLocalServer()
owner = desktop.Companion("main", server)
owner.work.timer.stop()
owner.tick.stop()
result = {}
values = {"size": 167, "gravity": 1125., "rebound": .64, "friction": 3.25, "throwForce": 1.35, "budgetUsd": .04}
labels = {"size":"角色宽度", "gravity":"重力", "rebound":"弹性", "friction":"地面摩擦",
          "throwForce":"甩出力度", "budgetUsd":"每日估算警戒线（美元，0 为关闭）"}


def pump(seconds):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        app.processEvents()
        time.sleep(.003)


def field(label):
    for form in owner.settings.findChildren(QFormLayout):
        for i in range(form.rowCount()):
            name = form.itemAt(i, QFormLayout.LabelRole)
            if name and isinstance(name.widget(), QLabel) and name.widget().text() == label:
                return form.itemAt(i, QFormLayout.FieldRole).widget()
    raise AssertionError("Missing settings control " + label)


def pixels(frame):
    im = frame.toImage().convertToFormat(QImage.Format_RGBA8888_Premultiplied)
    return bytes(im.constBits())


def check_blend(change):
    pet = owner.pet
    pet.frame.stop()
    pet.repaint()
    before = pet.last_image
    evidence = []
    def painted(frame):
        evidence.append((time.monotonic(), bool(pet.fading), hashlib.sha256(pixels(frame)).digest()))
    pet.rendered.connect(painted)
    try:
        change()
        pet.repaint()
        assert evidence and evidence[0][1] and pet.blend_timer.isActive()
        first = pet.last_image
        reference = QPixmap(first.size())
        reference.fill(Qt.transparent)
        painter = QPainter(reference)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawPixmap(reference.rect(), before)
        painter.end()
        assert pixels(first) == pixels(reference), "First blended frame differs from the preceding portrait"
        pump(.39)
        complete = next(row for row in evidence if not row[1])
        mid = {row[2] for row in evidence if row[1]}
        duration = round((complete[0] - evidence[0][0]) * 1000)
        assert len(mid) >= 3 and 150 <= duration <= 350, (len(mid), duration)
        return {"first_frame_preserved": True, "distinct_blend_frames": len(mid), "duration_ms": duration}
    finally:
        pet.rendered.disconnect(painted)


def test_patch():
    owner.config.update(muted=False, randomActions=False, whispers=False, voiceNotice=False)
    assert owner.config["blockedWords"] == "地名，天气"
    active = QRect(80, 60, 700, 520)
    parked = owner.pet.pos()
    with patch.object(desktop, "foreground", return_value=(active, False, None)):
        owner.setting("placement", "both")
        assert owner.pet.isVisible() and owner.copy.isVisible() and active.contains(owner.copy.geometry())
        assert owner.pet.pos() == parked, (owner.pet.pos(), parked)
        owner.setting("placement", "codex")
        assert active.contains(owner.pet.geometry()) and not owner.copy.isVisible()
    with patch.object(desktop, "foreground", return_value=(None, True, None)):
        owner.apply_placement()
        assert not owner.pet.isVisible() and not owner.pet.frame.isActive()
        owner.setting("hideFullscreen", True)
        owner.setting("placement", "desktop")
        assert not owner.pet.isVisible()
        owner.setting("hideFullscreen", False)
        assert owner.pet.isVisible()
    result["placement_policy_fixture"] = True

    menu = QMenu()
    owner.fill_menu(menu)
    gallery = next(sub for sub in menu.findChildren(QMenu) if sub.title() == "配图")
    entries = gallery.actions()
    serial = owner.serial
    gallery.popup(QPoint(80, 80))
    for entry in entries:
        gallery.setActiveAction(entry)
        app.processEvents()
        native = QPixmap(entry.data())
        expected = native.scaled(180, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        assert gallery.preview.isVisible() and not expected.isNull()
        assert pixels(expected) == pixels(gallery.preview.pixmap())
    QApplication.sendEvent(gallery, QEvent(QEvent.Leave))
    assert not gallery.preview.isVisible()
    gallery.close()
    assert owner.worker is None and owner.serial == serial and not owner.history
    result["preview"] = {"actual_matching_pixmaps":len(entries), "chat_starts":0, "hidden_on_leave":True}

    pump(.22)
    clip = next(k for k, spec in owner.pet.clips.items() if not spec.get("travel"))
    result["action_enter"] = check_blend(lambda: owner.pet.play(clip))
    def finish():
        owner.pet.until = 0
        owner.pet.advance()
    result["action_exit"] = check_blend(finish)
    assert owner.pet.drawn_key == owner.config["mapping"]["idle"]

    owner.open_settings()
    for key, number in values.items():
        field(labels[key]).setValue(number)
        assert owner.config[key] == number and json.loads(owner.cfgfile.read_bytes())[key] == number
    assert owner.pet.width() == values["size"] and owner.pet.config is owner.config
    words = field("禁用词（逗号分隔，可清空）")
    words.selectAll()
    words.insert("纸伞")
    assert not Rules(owner.config).allows("纸伞") and Rules(owner.config).allows("天气")
    words.selectAll()
    words.backspace()
    assert words.text() == owner.config["blockedWords"] == ""
    owner.settings.hide()
    result["live_numeric_controls"] = values
    result["edited_then_cleared_words"] = True

    ledger = owner.work.ledger
    stamp = time.time()
    sample = dict(input_tokens=10000, cached_input_tokens=2000, output_tokens=1000,
                  reasoning_output_tokens=700, total_tokens=11000)
    root_id, child_id = "parent", "child"
    for thread, model, tier, role in ((root_id, "gpt-6.2-sol","default","root"),
                                      (child_id,"gpt-6.2-astra","priority","child")):
        base = dict(thread=thread, turn="root-turn" if role == "root" else "child-turn",
                    role=role, stamp=stamp, model=model, tier=tier)
        if role == "child":
            base.update(parent_thread=root_id, root_turn="root-turn", parent_turn="root-turn")
        ledger.observe(dict(base, kind="start"))
        usage = dict(base, kind="usage", total=sample, last=sample)
        ledger.observe(usage)
        ledger.observe(usage)
        if role == "child":
            ledger.observe(dict(base, kind="end"))
    root_row, child_row = ledger.turns["parent/root-turn"], ledger.turns["child/child-turn"]
    expected_root = (8000*2 + 2000*.1 + 1000*10)/1e6
    expected_child = (8000*16 + 2000*.8 + 1000*80)/1e6
    day = datetime.date.today().isoformat()
    assert abs(root_row["apiUsd"]-expected_root) < 1e-10 and abs(child_row["apiUsd"]-expected_child) < 1e-10
    assert ledger.belongs(child_row, root_row) and root_row["status"] == "进行中"
    assert ledger.days[day]["missing"] == 0 and abs(ledger.days[day]["usd"]-expected_child-expected_root) < 1e-10
    text = ledger.view("parent/root-turn")["text"]
    assert "合计 22,000 tokens" in text and "$0.235800" in text
    result["price_fixture"] = {"root_standard_sol_usd": expected_root, "child_priority_astra_usd": expected_child,
                               "family_usd":round(expected_root+expected_child, 6), "tokens":22000,
                               "cached_input_per_turn":2000, "reasoning_included_per_turn":700,
                               "repeated_samples_did_not_charge":True}
    owner.setting("budgetUsd", 0)
    owner.periodic()
    assert not owner.card.isVisible() and not ledger.warned
    owner.setting("budgetUsd", values["budgetUsd"])
    owner.periodic()
    assert owner.pet.action == "waving" and owner.card.isVisible()
    assert "$0.2358" in owner.card.body.text() and ledger.warned == day
    owner.card.close_card()
    owner.periodic()
    assert not owner.card.isVisible()
    result["budget"] = {"zero_disables":True, "waving_and_bubble":True, "alerts_today":1}


try:
    if args.readback:
        assert all(owner.config[k] == v for k, v in values.items())
        assert owner.config["blockedWords"] == "" and owner.pet.width() == values["size"]
        assert not owner.work.ledger.budget_alert(values["budgetUsd"])
    else:
        test_patch()
finally:
    owner.shutdown()
    for widget in app.topLevelWidgets():
        widget.hide()
    for connection in (owner.work.history.db, owner.work.history.meta_db):
        if connection is not None:
            connection.close()
    owner.work.rollouts.close()
if scratch:
    try:
        subprocess.run([sys.executable,"-X","utf8","-B",str(Path(__file__).resolve()),
                        "--readback",str(root)], check=True, timeout=30)
        result["new_process"] = {"numeric_controls_restored":True, "empty_word_list_restored":True,
                                 "budget_ack_restored":True}
        if args.output:
            args.output.write_text(json.dumps(result, indent=2), encoding="utf8")
        print(json.dumps(result))
    finally:
        scratch.cleanup()
