from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication,QCheckBox,QComboBox,QDateTimeEdit,QDialog,QDialogButtonBox,QFileDialog,
    QFormLayout,QFrame,QHBoxLayout,QLayout,QInputDialog,QLabel,QLineEdit,QListWidget,QMenu,QMessageBox,QPushButton,
    QScrollArea,QDoubleSpinBox,QSpinBox,QTabWidget,QTextEdit,QVBoxLayout,QWidget)
from common import ART, CODEX, DATA, ROOT
from model_store import TEXT, VISION, PROJECTOR
from pet import FLAGS, ROWS
import ctypes
import tempfile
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
        self.body.setStyleSheet("font-family:'YouYuan','KaiTi','Microsoft YaHei UI';font-weight:600;font-size:17px;background:transparent")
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
            path=Path(self.attachment.name)/"clipboard.png"
            if picture.save(str(path)):
                self.photo=str(path)
                self.image.setToolTip("已附上剪贴板图片")
                self.send.setEnabled(True)

    def snip_image(self):
        clipboard=QApplication.clipboard()
        def changed():
            timer.stop()
            clipboard.dataChanged.disconnect(changed)
            if self.mode=="input": self.paste_image()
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
            self.face.picture=(QPixmap(str(ROOT/"src/web/portraits"/("focused-0.png" if detail else "curious-0.png")))
                               if self.owner.config["pack"]=="cartethyia" else self.owner.pet.image())
            self.face.update()
        self.history_button.setVisible(compose)
        self.send.setEnabled(bool(self.input.text().strip() or self.photo))
        for w in (self.paste,self.snip,self.mic): w.setVisible(compose)
        if new:
            self.name.setText(self.owner.config["pack"].capitalize())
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


class Settings(QDialog):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        cfg=owner.config
        self.setWindowTitle("卡提希娅 · 设置")
        self.resize(535,535)
        box=QVBoxLayout(self)
        tabs=QTabWidget()
        box.addWidget(tabs)
        def page(name):
            w=QWidget()
            form=QFormLayout(w)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            scroll=QScrollArea(widgetResizable=True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setWidget(w)
            tabs.addTab(scroll,name)
            return form
        def spin(key,label,low,high):
            field=QSpinBox(minimum=low,maximum=high,value=cfg[key])
            field.valueChanged.connect(lambda v:owner.setting(key,v))
            form.addRow(label,field)
        def decimal(key,label,low,high,step):
            field=QDoubleSpinBox()
            field.setRange(low,high)
            field.setSingleStep(step)
            field.setValue(cfg[key])
            field.valueChanged.connect(lambda v:owner.setting(key,v))
            form.addRow(label,field)
        def check(key,label):
            field=QCheckBox(label,checked=bool(cfg.get(key)))
            field.toggled.connect(lambda v:owner.setting(key,v))
            form.addRow(field)
        def line(key,label):
            field=QLineEdit(str(cfg.get(key,"")))
            field.textEdited.connect(lambda v:owner.setting(key,v))
            form.addRow(label,field)
        def combo(key,label,values,editable=False):
            field=QComboBox(editable=editable)
            field.addItems(list(dict.fromkeys([str(cfg.get(key,""))]+values)))
            field.currentTextChanged.connect(lambda v:owner.setting(key,v))
            form.addRow(label,field)
            return field
        form=page("角色")
        switch=QComboBox()
        for name,key in (("仅桌面","desktop"),("仅 Codex 窗口","codex"),("两个位置","both"),("关闭","off")):
            switch.addItem(name,key)
        switch.setCurrentIndex(max(0,switch.findData(cfg.get("placement","desktop"))))
        switch.currentIndexChanged.connect(lambda i:owner.setting("placement",switch.itemData(i)))
        form.addRow("显示位置",switch)
        check("hideFullscreen","其他应用全屏时隐藏桌面桌宠")
        decimal("budgetUsd","每日估算警戒线（美元，0 为关闭）",0,100000,.1)
        decimal("gravity","重力",100,3000,50)
        decimal("rebound","弹性",.1,.94,.02)
        decimal("friction","地面摩擦",.5,8,.25)
        decimal("throwForce","甩出力度",.25,2,.05)
        spin("size","角色宽度",64,350)
        form.addRow(button("移到鼠标所在屏幕",owner.recover))
        combo("pack","角色包",["cartethyia"]+[p.name for p in (CODEX/"pets").glob("*") if (p/"pet.json").exists()])
        combo("shortcut","唤醒快捷键  Ctrl + Alt +",["P","K","J"])
        form.addRow(button("打开独立伙伴档案",owner.new_profile))
        self.connection=QLabel()
        self.connection.setWordWrap(True)
        form.addRow(self.connection)
        form.addRow(button("连接本机 Codex",owner.register))
        form=page("聊天")
        persona=QTextEdit(cfg["persona"])
        persona.setMaximumHeight(74)
        persona.textChanged.connect(lambda:owner.setting("persona",persona.toPlainText()[:3000]))
        form.addRow("人设",persona)
        spin("rounds","保留上下文（轮）",1,50)
        combo("model","文字模型",[TEXT]+[p.name for p in (DATA/"runtime").glob("*.gguf")],True)
        combo("vision","视觉模型",[VISION],True)
        combo("projector","视觉投影",[PROJECTOR],True)
        combo("backend","推理后端",["auto","cpu"])
        self.download=QLabel("模型保存在本机。仅使用工作提醒时无需下载。")
        self.download.setWordWrap(True)
        form.addRow(self.download)
        form.addRow(button("下载并校验文字模型",lambda:owner.download(False)),button("下载并校验视觉模型",lambda:owner.download(True)))
        check("chatImages","聊天可选配图")
        check("whisperImages","碎碎念及点播台词配图")
        check("chatActions","聊天可选动作")
        spin("chatImageLimit","聊天配图目录上限（0 为全部）",0,500)
        check("voiceChat","朗读聊天回复")
        check("dreams","允许偶尔说梦话")
        line("blockedWords","禁用词（逗号分隔，可清空）")
        form=page("模型线路")
        self.model_fields={}
        sources={"local":"本地 GGUF","api":"兼容 Chat Completions API","codex":"当前 Codex 账户","inherit":"跟随聊天"}
        for key,label,choices in (("chatSource","聊天线路",("local","api","codex")),
                                  ("whisperSource","碎碎念线路",("inherit","local","api","codex"))):
            pick=QComboBox()
            for code in choices:
                pick.addItem(sources[code],code)
            pick.setCurrentIndex(max(0,pick.findData(cfg.get(key))))
            pick.currentIndexChanged.connect(lambda i,p=pick,k=key:owner.setting(k,p.itemData(i)))
            form.addRow(label,pick)
        line("apiURL","兼容 API 基址（含 /v1）")
        line("apiKeyEnv","API 密钥环境变量名")
        form.addRow(button("管理此地址的 Windows 凭据",owner.edit_credential))
        for key,label in (("apiModel","聊天 · API 模型"),("whisperApiModel","碎碎念 · API 模型"),
                          ("codexModel","聊天 · Codex 模型"),("whisperCodexModel","碎碎念 · Codex 模型"),
                          ("whisperModel","碎碎念 · 本地 GGUF")):
            self.model_fields[key]=combo(key,label,[p.name for p in (DATA/"runtime").glob("*.gguf")] if key=="whisperModel" else [],True)
        self.model_status=QLabel()
        self.model_status.setWordWrap(True)
        form.addRow(button("测试聊天连接并列出模型",lambda:owner.test_route(False)),
                    button("测试碎碎念连接并列出模型",lambda:owner.test_route(True)))
        form.addRow(self.model_status)
        form=page("提醒")
        check("trackCost","向 Codex 查询每轮会话的积分和金额基线")
        for key,label in (("notifications","任务和审批气泡"),("focus","手动专注"),("whispers","定时碎碎念"),
                          ("voiceNotice","朗读任务通知"),("voiceTodo","朗读待办"),("voiceWhisper","朗读碎碎念"),("localTime","聊天附上本地时间")):
            check(key,label)
        spin("minutes","碎碎念间隔（分钟）",5,360)
        spin("quietStart","安静时段开始（小时）",0,23)
        spin("quietEnd","安静时段结束（小时）",0,23)
        check("weatherEnabled","查询 Open-Meteo 天气（发送城市及坐标）")
        line("weatherCity","城市")
        form=page("动作")
        check("randomActions","随机动作")
        check("roaming","允许角色漫游")
        for key,label in LABELS.items():
            field=QComboBox()
            field.addItems(ROWS+list(owner.pet.clips))
            field.setCurrentText(cfg["mapping"].get(key,"idle"))
            field.currentTextChanged.connect(lambda v,k=key:owner.mapping(k,v))
            form.addRow(label,field)
        box.addWidget(button("完成",self.close))

    def show_front(self):
        from common import read
        status=read(DATA/"connection.json",{})
        self.connection.setText("已注册。可到 Codex 设置 → Hooks 审阅桌宠钩子。" if status.get("ok") else status.get("message","基础工作状态使用本地会话记录。"))
        self.showNormal()
        self.raise_()
        self.activateWindow()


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

