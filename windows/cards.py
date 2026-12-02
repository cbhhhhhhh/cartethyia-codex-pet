from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication,QCheckBox,QComboBox,QDateTimeEdit,QDialog,QDialogButtonBox,QFileDialog,
    QFormLayout,QFrame,QHBoxLayout,QLayout,QInputDialog,QLabel,QLineEdit,QListWidget,QMenu,QMessageBox,QPushButton,
    QScrollArea,QDoubleSpinBox,QSpinBox,QTabWidget,QTextEdit,QVBoxLayout,QWidget)
from common import ART, CODEX, DATA, ROOT
from pet import FLAGS, ROWS
import ctypes
import tempfile
import uuid
from pathlib import Path
import datetime
import random
import reminders

LABELS={"idle":"待机","thinking":"思考","working":"工作","review":"检查","success":"完成","error":"失败","waiting-for-approval":"等待审批"}
STYLE="""
QWidget {font-family:'Microsoft YaHei UI','Microsoft YaHei'; font-size:13px; color:#393740}
QDialog {background:#f7f5f0} QFrame#card {background:#fffaf2;border:1px solid #d4c8b5;border-radius:16px}
QPushButton {background:#f0e9dc;border:1px solid #d1c3ac;border-radius:7px;padding:4px 9px}
QPushButton:hover {background:#e4d7be} QLineEdit,QSpinBox,QComboBox,QTextEdit,QListWidget,QDateTimeEdit {background:white;border:1px solid #cfc6b9;border-radius:5px;padding:4px}
QTabWidget::pane {border:0} QLabel#name {font-weight:bold;color:#666343}
"""


def button(label, callback):
    b=QPushButton(label)
    b.clicked.connect(lambda checked=False:callback())
    return b


class Illustration(QWidget):
    def __init__(self):
        super().__init__()
        self.picture=QPixmap()
        self.setFixedHeight(111)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if getattr(self,"medallion",False):
            rect=QRectF(self.rect()).adjusted(1,1,-1,-1)
            path=QPainterPath()
            path.addRoundedRect(rect,10,10)
            p.setClipPath(path)
            p.fillPath(path,QColor("#e8eeea"))
            p.setPen(QPen(QColor("#cdbf9d"),.8))
            p.setBrush(QColor("#faf7ee"))
            p.drawEllipse(rect.adjusted(3,4,-3,-4))
        if not self.picture.isNull():
            size=self.picture.size().scaled(self.size(),Qt.KeepAspectRatio)
            left=(self.width()-size.width())/2
            top=(self.height()-size.height())/2
            p.drawPixmap(QRectF(left,top,size.width(),size.height()),self.picture,QRectF(self.picture.rect()))
        p.end()


class PictureMenu(QMenu):
    """Keep the illustration preview visible only while its menu entry is selected."""

    def __init__(self, parent):
        super().__init__("配图", parent)
        self.preview = QLabel(self, Qt.ToolTip | Qt.FramelessWindowHint |
                              Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.preview.setAttribute(Qt.WA_ShowWithoutActivating)
        self.preview.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.preview.setStyleSheet("background:#fffaf2; border:1px solid #cfc6b9; padding:4px")
        self.hovered.connect(self.preview_action)
        self.aboutToHide.connect(self.preview.hide)

    def preview_action(self, action):
        picture = QPixmap(action.data() or "")
        if picture.isNull():
            self.preview.hide()
            return
        self.preview.setPixmap(picture.scaled(180, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.preview.adjustSize()
        item = self.actionGeometry(action)
        right = self.mapToGlobal(item.topRight() + QPoint(9, 0))
        area = self.screen().availableGeometry()
        x = right.x()
        if x + self.preview.width() > area.right() + 1:
            x = self.mapToGlobal(item.topLeft()).x() - self.preview.width() - 8
        y = min(right.y(), area.bottom() + 1 - self.preview.height())
        self.preview.move(max(area.left(), x), max(area.top(), y))
        self.preview.show()

    def leaveEvent(self, event):
        self.preview.hide()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        action = self.actionAt(event.position().toPoint())
        if action is None:
            self.preview.hide()
        elif not self.preview.isVisible():
            self.preview_action(action)


class Card(QWidget):
    def __init__(self, owner):
        super().__init__(None, FLAGS)
        self.owner=owner
        self.mode=""
        self.generation=0
        self.photo=None
        self.setWindowTitle("Cartethyia · 气泡")
        self.setAttribute(Qt.WA_TranslucentBackground)
        outer=QVBoxLayout(self)
        outer.setSizeConstraint(QLayout.SetNoConstraint)
        outer.setContentsMargins(4,4,4,16)
        self.point_down=True
        self.pointer_x=145
        self.panel=QFrame()
        outer.addWidget(self.panel)
        self.box=QVBoxLayout(self.panel)
        self.box.setContentsMargins(10,6,10,7)
        self.box.setSpacing(4)
        self.setStyleSheet("QPushButton{background:transparent;border:0;color:#46655f;padding:1px 3px} QPushButton:hover{background:#ebeee6} QPushButton:disabled{color:#aaa} QLineEdit{background:transparent;border:0} QScrollArea{background:transparent;border:0}")
        def icon(glyph,title,callback):
            w=button(glyph,callback)
            w.setStyleSheet("font-family:'Segoe MDL2 Assets';font-size:14px")
            w.setToolTip(title)
            w.setAccessibleName(title)
            w.setFixedSize(23,24)
            return w
        head=QHBoxLayout()
        self.name=QLabel("Cartethyia",objectName="name")
        self.name.setStyleSheet("font-family:Georgia,serif;font-style:italic;font-weight:700;font-size:14px;color:#48635b")
        head.addWidget(self.name)
        head.addStretch()
        self.history_button=icon("\ue81c","聊天记录",owner.history_window)
        head.addWidget(self.history_button)
        self.close_btn=icon("\ue8bb","收起",self.dismiss)
        head.addWidget(self.close_btn)
        self.box.addLayout(head)
        self.portrait=Illustration()
        self.box.addWidget(self.portrait)
        self.body=QLabel()
        self.body.setTextFormat(Qt.PlainText)
        self.body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.body.setWordWrap(True)
        self.body.setStyleSheet("font-family:'LXGW WenKai','Microsoft YaHei UI';font-weight:normal;font-size:17px;background:transparent")
        self.scroll=QScrollArea()
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.body)
        self.box.addWidget(self.scroll,1)
        self.turns=QComboBox()
        self.turns.currentIndexChanged.connect(lambda i:owner.usage_selection(self.turns.itemData(i)))
        self.box.addWidget(self.turns)
        self.input=QLineEdit(placeholderText="和卡提聊聊…",maxLength=2000)
        self.input.setStyleSheet("font-family:'LXGW WenKai','Microsoft YaHei UI';font-size:16px")
        self.input.returnPressed.connect(self.submit)
        self.inline=QHBoxLayout()
        self.face=Illustration()
        self.face.medallion=True
        self.face.setFixedSize(48,46)
        self.inline.addWidget(self.face)
        self.inline.addWidget(self.input,1)
        self.detail=QLabel()
        self.detail.setWordWrap(True)
        self.detail.setTextFormat(Qt.PlainText)
        self.detail.setStyleSheet("font-family:'YouYuan','Microsoft YaHei UI';font-size:13px")
        self.inline.addWidget(self.detail,1)
        self.detail_close=icon("\ue8bb","收起",self.dismiss)
        self.inline.addWidget(self.detail_close)
        self.box.addLayout(self.inline)
        row=QHBoxLayout()
        self.image=icon("\ueb9f","选择本地图片",self.pick_image)
        self.paste=icon("\ue77f","粘贴剪贴板图片",self.paste_image)
        self.snip=icon("\ue7c3","截取屏幕区域",self.snip_image)
        self.mic=icon("\ue720","Windows 语音输入",self.dictate)
        self.send=button("发送",self.submit)
        self.stop=button("中断",self.owner.cancel_chat)
        self.reply=button("回复",self.compose)
        self.read_aloud=icon("\ue767","朗读这句话",lambda:owner.speak(self.body.text()))
        self.jump=button("打开对应会话",lambda:owner.jump(owner.last_thread))
        for w in (self.image,self.paste,self.snip,self.mic,self.stop,self.reply,self.jump):
            row.addWidget(w)
        row.addStretch()
        row.addWidget(self.read_aloud)
        row.addWidget(self.send)
        self.box.addLayout(row)
        self.input.textChanged.connect(lambda:self.send.setEnabled(bool(self.input.text().strip() or self.photo)))
        self.attachment=tempfile.TemporaryDirectory(prefix="cartethyia-image-")

    def dismiss(self):
        if self.mode=="caption": self.owner.dismissed=True
        if self.mode=="stream": self.owner.cancel_chat(False)
        self.close_card()
        self.owner.restore_card()

    def dictate(self):
        self.input.setFocus()
        send=ctypes.windll.user32.keybd_event
        for key,flags in ((0x5B,0),(0x48,0),(0x48,2),(0x5B,2)): send(key,0,flags,0)

    def paste_image(self):
        picture=QApplication.clipboard().image()
        if not picture.isNull():
            path=Path(self.attachment.name)/(uuid.uuid4().hex+".png")
            if picture.save(str(path)):
                self.photo=str(path)
                self.image.setToolTip("已附上剪贴板图片")
                self.send.setEnabled(True)

    def snip_image(self):
        clipboard=QApplication.clipboard()
        generation=self.generation
        def changed():
            timer.stop()
            clipboard.dataChanged.disconnect(changed)
            if self.mode=="input" and self.generation==generation: self.paste_image()
        timer=QTimer(self,singleShot=True,interval=60000)
        timer.timeout.connect(lambda:clipboard.dataChanged.disconnect(changed))
        clipboard.dataChanged.connect(changed)
        timer.start()
        QDesktopServices.openUrl(QUrl("ms-screenclip:"))

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y=1 if self.point_down else 11
        rect=QRectF(1,y,self.width()-2,self.height()-13)
        bubble=QPainterPath()
        bubble.addRoundedRect(rect,16,16)
        edge=rect.bottom() if self.point_down else rect.top()
        join=edge+(-1 if self.point_down else 1)
        tip=QPainterPath(QPointF(self.pointer_x-10,join))
        tip.lineTo(self.pointer_x,edge+(10 if self.point_down else -10))
        tip.lineTo(self.pointer_x+10,join)
        tip.closeSubpath()
        p.setPen(QPen(QColor("#c6cdbf"),1))
        p.setBrush(QColor("#fffcf5"))
        p.drawPath(bubble.united(tip))
        p.end()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if self.mode and self.minimumSize()==self.maximumSize() and self.size()!=self.maximumSize():
            QTimer.singleShot(0,self.layout_at_pet)

    def layout_at_pet(self):
        if self.size()!=self.maximumSize(): self.resize(self.maximumSize())
        pet=self.owner.card_pet
        area=pet.screen().availableGeometry()
        x=max(area.left(),min(pet.x()+(pet.width()-self.width())//2,area.right()+1-self.width()))
        self.pointer_x=max(22,min(self.width()-22,pet.frameGeometry().center().x()-x))
        y=pet.y()-self.height()+4
        self.point_down=y>=area.top()
        if not self.point_down:
            y=min(area.bottom()+1-self.height(),pet.y()+pet.height()-3)
        self.layout().setContentsMargins(4,4 if self.point_down else 16,4,16 if self.point_down else 4)
        self.move(x,max(area.top(),y))
        self.update()

    def display(self,mode,text="",emotion="calm",new=True,art=None):
        mode_changed=self.mode!=mode
        self.mode=mode
        self.body.setText(text)
        detail=mode=="work"
        compose=mode=="input"
        speech=mode in ("reply","cue","caption","notice","todo","dream","stream")
        self.body.setAlignment(Qt.AlignHCenter|Qt.AlignTop if len(text)<45 and speech else Qt.AlignLeft|Qt.AlignTop)
        self.scroll.setVisible(bool(text) and not detail)
        self.detail.setVisible(detail)
        self.detail_close.setVisible(detail)
        self.detail.setText(text if detail else "")
        self.name.setVisible(not detail)
        self.close_btn.setVisible(not detail)
        self.face.setVisible(compose or detail)
        if compose or detail:
            self.face.setFixedSize(65,76) if detail else self.face.setFixedSize(48,46)
            face_file = self.owner.pet.cliproot / "portraits" / ("focused-0.png" if detail else "curious-0.png")
            self.face.picture = QPixmap(str(face_file)) if face_file.is_file() else self.owner.pet.image()
            self.face.update()
        self.history_button.setVisible(compose)
        self.send.setEnabled(bool(self.input.text().strip() or self.photo))
        for w in (self.paste,self.snip,self.mic): w.setVisible(compose)
        if new:
            self.name.setText(self.owner.character["nameEN"])
            self.input.setPlaceholderText("和"+self.owner.character["shortName"]+"聊聊…")
            self.portrait.picture = QPixmap(str(art)) if art else QPixmap()
            self.portrait.update()
        self.portrait.setVisible(not self.portrait.picture.isNull())
        self.turns.setVisible(mode == "usage")
        self.read_aloud.setVisible(speech and mode!="stream")
        if compose: self.setFixedSize(312,148)
        elif detail: self.setFixedSize(288,122)
        elif mode in ("usage","quota"): self.setFixedSize(366,310)
        else: self.setFixedSize(273,min(440,124+len(text)//14*22+(111 if not self.portrait.picture.isNull() else 0)))
        for widget,on in ((self.input,mode=="input"),(self.image,mode=="input"),(self.send,mode=="input"),
                          (self.stop,mode=="stream"),(self.reply,speech and mode!="stream" and not (mode=="notice" and self.owner.last_thread)),
                          (self.jump,mode=="notice" and bool(self.owner.last_thread))):
            widget.setVisible(on)
        self.setAttribute(Qt.WA_ShowWithoutActivating,mode!="input")
        self.layout_at_pet()
        self.show()
        if mode_changed: QTimer.singleShot(50,self.layout_at_pet)
        if mode=="input":
            self.raise_()
            self.activateWindow()
            self.input.setFocus()

    def close_card(self):
        self.hide()
        self.mode=""
        self.photo=None
        self.image.setToolTip("选择本地图片")

    def compose(self):
        if self.owner.cancel is not None:
            self.display("stream",self.owner.partial or "正在思考…","focused")
        else:
            self.display("input")

    def pick_image(self):
        path,_=QFileDialog.getOpenFileName(self,"选择本地图片","","PNG / JPEG (*.png *.jpg *.jpeg)")
        if path:
            self.photo=path
            self.image.setToolTip("已选图片")
            self.send.setEnabled(True)

    def submit(self):
        value=self.input.text().strip()
        if value or self.photo:
            value=value or "看看这张图。"
            photo=self.photo
            self.photo=None
            self.image.setToolTip("选择本地图片")
            self.input.clear()
            self.owner.chat(value,photo)


class Tasks(QDialog):
    def __init__(self,owner):
        super().__init__()
        self.base=DATA if owner.profile=="main" else owner.folder
        self.setWindowTitle("卡提希娅 · 待办")
        self.resize(410,320)
        box=QVBoxLayout(self)
        self.list=QListWidget()
        box.addWidget(self.list)
        self.text=QLineEdit(placeholderText="新待办")
        box.addWidget(self.text)
        self.due=QCheckBox("设置到期时间")
        self.date=QDateTimeEdit(datetime.datetime.now()+datetime.timedelta(hours=1),calendarPopup=True)
        box.addWidget(self.due)
        box.addWidget(self.date)
        row=QHBoxLayout()
        for title,action in [("添加",self.add),("完成 / 重开",self.toggle),("删除",self.remove)]:
            row.addWidget(button(title,action))
        box.addLayout(row)
        self.refresh()

    def refresh(self):
        self.list.clear()
        self.items=reminders.items(self.base)
        for item in self.items:
            due=datetime.datetime.fromtimestamp(item["due"]).strftime("  %m-%d %H:%M") if item["due"] else ""
            self.list.addItem(("✓  " if item["done"] else "○  ")+item["text"]+due)

    def add(self):
        if self.text.text().strip():
            when=self.date.dateTime().toPython().astimezone().isoformat() if self.due.isChecked() else None
            reminders.add(self.base,dict(text=self.text.text()[:256],due=when))
            self.text.clear()
            self.refresh()

    def toggle(self):
        i=self.list.currentRow()
        if i>=0:
            reminders.toggle(self.base,self.items[i]["id"])
            self.refresh()

    def remove(self):
        i=self.list.currentRow()
        if i>=0 and QMessageBox.question(self,"删除待办","删除选中的待办？")==QMessageBox.Yes:
            reminders.delete(self.base,self.items[i]["id"])
            self.refresh()

