import threading
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWizard, QWizardPage)
import characters
import roles
from common import read
from pet import ROWS, COUNTS, Pet


class CharacterLibrary(QDialog):
    finished_job = Signal(str, str, object, str)

    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setWindowTitle("Codex Pet Plus · 角色库")
        self.resize(530, 430)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        layout.addLayout(row, 1)
        self.list = QListWidget()
        row.addWidget(self.list, 1)
        side = QVBoxLayout()
        row.addLayout(side, 2)
        self.title = QLabel()
        self.description = QLabel(wordWrap=True)
        self.preview = QLabel(alignment=Qt.AlignCenter)
        self.preview.setMinimumHeight(158)
        self.actions = QComboBox()
        for widget in (self.title, self.description, self.preview, self.actions):
            side.addWidget(widget)
        self.action_sheet = QPixmap()
        self.actions.currentIndexChanged.connect(self.start_preview)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.use = QPushButton("切换到")
        self.importer = QPushButton("导入本地角色包…")
        self.update_btn = QPushButton("检查角色更新")
        for btn in (self.importer, self.update_btn, self.use):
            controls.addWidget(btn)
        self.feedback = QLabel(wordWrap=True)
        layout.addWidget(self.feedback)
        self.timer = QTimer(self, interval=45)
        self.timer.timeout.connect(self.draw)
        self.use.clicked.connect(self.activate)
        self.importer.clicked.connect(self.import_file)
        self.update_btn.clicked.connect(lambda: self.job("update" if self.new_version else "check", self.selection()))
        self.list.currentItemChanged.connect(self.selection_changed)
        self.finished_job.connect(self.complete)
        self.busy = False
        self.refresh(owner.config["pack"])

    def selection(self):
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item else ""

    def refresh(self, selected):
        self.list.blockSignals(True)
        self.list.clear()
        for key in roles.available():
            info = roles.info(key)
            item = QListWidgetItem(info["name"])
            if info["cover"]:
                item.setIcon(QIcon(str(characters.root(key) / info["cover"])))
            item.setData(Qt.UserRole, key)
            self.list.addItem(item)
            if key == selected:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        if not self.selection():
            self.list.setCurrentRow(0)
        self.selection_changed()

    def selection_changed(self, *_):
        key = self.selection()
        if not key:
            return
        self.base = characters.root(key)
        info = roles.info(key)
        self.title.setText(info["name"] + "  " + info["version"])
        self.description.setText(info["description"])
        self.use.setText("当前角色" if self.owner.config["pack"] == key else "切换到" + info["name"])
        self.use.setEnabled(self.owner.config["pack"] != key and not self.busy)
        self.clips = read(self.base / "pet-plus.json", {}).get("clips", {})
        self.art = read(self.base / "pet.json", {})
        self.actions.blockSignals(True)
        self.actions.clear()
        self.actions.addItems(ROWS + list(self.clips))
        self.actions.blockSignals(False)
        self.new_version = ""
        self.update_btn.setText("检查角色更新")
        self.update_btn.setEnabled(bool(info["version"]) and not self.busy)
        self.feedback.clear()
        self.start_preview()

    def start_preview(self, *_):
        action = self.actions.currentText()
        self.spec = self.clips.get(action)
        filename = self.spec["file"] if self.spec else self.art.get("spritesheetPath", "spritesheet.webp")
        self.action_sheet = QPixmap(str(self.base / filename))
        self.started = time.monotonic()
        self.draw()

    def draw(self):
        if self.action_sheet.isNull():
            self.preview.clear()
            return
        elapsed = time.monotonic() - self.started
        if self.spec:
            w = self.action_sheet.width() // self.spec["frames"]
            frame = self.action_sheet.copy(Pet.frame_index(self.spec, elapsed)*w, 0, w, self.action_sheet.height())
        else:
            row = max(0, self.actions.currentIndex())
            frame = self.action_sheet.copy(int(elapsed*8) % COUNTS[row]*192, row*208, 192, 208)
        self.preview.setPixmap(frame.scaled(157, 170, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def showEvent(self, event):
        self.timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def activate(self):
        self.owner.select_role(self.selection())
        self.selection_changed()

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入本地角色包", "", "角色包 (*.petpack)")
        if path:
            self.job("import", path)

    def job(self, op, target):
        if self.busy:
            return
        self.busy = True
        self.list.setEnabled(False)
        for w in (self.use, self.update_btn, self.importer):
            w.setEnabled(False)
        self.feedback.setText("正在校验角色包…" if op == "import" else "正在读取角色更新…")
        def run():
            try:
                result = characters.install(Path(target)) if op == "import" else characters.update(target, op == "update")
                self.finished_job.emit(op, target, result, "")
            except Exception as e:
                self.finished_job.emit(op, target, {}, str(e))
        threading.Thread(target=run, daemon=True).start()

    def complete(self, op, target, result, error):
        self.busy = False
        self.list.setEnabled(True)
        self.importer.setEnabled(True)
        self.refresh(result.get("id", self.selection()))
        if error:
            self.feedback.setText(error)
        elif op == "check" and result["current"] != result["available"]:
            self.new_version = result["available"]
            self.update_btn.setText("更新至 " + self.new_version)
            self.feedback.setText("可单独更新此角色。")
        elif op == "check":
            self.feedback.setText("已是最新角色版本（" + result["current"] + "）。")
        else:
            if op == "update" and target == self.owner.config["pack"]:
                self.owner.select_role(target, reload=True)
            self.feedback.setText("角色包已导入。" if op == "import" else "角色包已更新。")


class Onboarding(QWizard):
    def __init__(self, owner):
        super().__init__()
        self.setWindowTitle("Codex Pet Plus · 首次设置")
        self.setButtonText(QWizard.NextButton, "下一步")
        self.setButtonText(QWizard.BackButton, "上一步")
        self.setButtonText(QWizard.FinishButton, "完成并连接 Codex")
        self.setButtonText(QWizard.CancelButton, "稍后")
        self.owner = owner
        appearance = QWizardPage()
        appearance.setTitle("选择你的桌宠")
        form = QFormLayout(appearance)
        self.role = QComboBox()
        for role in roles.available():
            self.role.addItem(roles.info(role)["name"], role)
        self.placement = QComboBox()
        for text, val in zip(("仅桌面","仅 Codex 窗口","两个位置","关闭"), ("desktop","codex","both","off")):
            self.placement.addItem(text, val)
        form.addRow("角色", self.role)
        form.addRow("显示位置", self.placement)
        self.addPage(appearance)
        model = QWizardPage()
        model.setTitle("选择聊天来源")
        model.setSubTitle("仅工作提醒可以离线使用。选择聊天服务后，人设、消息和选用的上下文会发送给该服务。")
        self.source = QComboBox()
        for text, val in (("仅工作提醒","off"),("Codex 账户","codex"),("兼容 API","api")):
            self.source.addItem(text, val)
        QFormLayout(model).addRow("对话来源", self.source)
        self.addPage(model)
        for field, key in ((self.role, "pack"), (self.placement, "placement"), (self.source, "chatSource")):
            field.setCurrentIndex(max(0, field.findData(owner.config[key])))

    def accept(self):
        self.owner.select_role(self.role.currentData())
        self.owner.setting("placement", self.placement.currentData())
        self.owner.setting("chatSource", self.source.currentData())
        self.owner.finish_onboarding()
        super().accept()
