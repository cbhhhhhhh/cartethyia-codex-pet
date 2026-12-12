"""Seven native, immediately applied settings pages for the current pet profile."""
import threading
import subprocess
from urllib.parse import urlsplit

from PySide6.QtCore import Qt, Signal, QSignalBlocker
from PySide6.QtWidgets import (QAbstractSpinBox, QCheckBox, QComboBox, QDialog, QDoubleSpinBox,
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea,
    QSizePolicy, QSpinBox, QTabWidget, QTextEdit, QVBoxLayout, QWidget)
import legacy
import speech
from pet import ROWS
from providers import endpoint, list_models
from win_credentials import save_key

STATES = (("error","任务失败"),("idle","空闲"),("review","检查结果"),("success","任务完成"),
          ("thinking","思考中"),("waiting-for-approval","等待审批"),("working","执行中"))
SOURCE = (("仅工作提醒","off"),("兼容 API","api"),("Codex 账户","codex"))
WHISPER = (("跟随聊天","inherit"),("关闭","off"),("兼容 API","api"),("Codex 账户","codex"))
PLACEMENT = (("仅桌面","desktop"),("仅 Codex 窗口","codex"),("两个位置","both"),("关闭","off"))


class Settings(QDialog):
    model_result = Signal(int, str, object, str)
    voice_result = Signal(object)

    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setWindowTitle("Codex Pet Plus · 设置")
        self.resize(654, 622)
        self.setMinimumSize(522, 476)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("settingsTabs")
        self.tabs.setStyleSheet("QTabWidget#settingsTabs::tab-bar{alignment:center}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.addWidget(self.tabs)
        self.fields, self.forms, self.mapping_fields = {}, {}, {}
        self.numeric_rows = {}
        self.model_rows = {}
        self.model_sequence = 0
        self.voices_loaded = False
        for title in ("桌面","运动","聊天","模型","环境","声音与提醒","动作","高级"):
            outer = QWidget()
            self.tabs.addTab(outer, title)
            column = QVBoxLayout(outer)
            column.setContentsMargins(12, 9, 12, 9)
            scroll = QScrollArea()
            scroll.setFrameShape(QScrollArea.NoFrame)
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            column.addWidget(scroll)
            pane = QWidget()
            scroll.setWidget(pane)
            center = QVBoxLayout(pane)
            center.setContentsMargins(8, 6, 8, 6)
            if title != "模型":
                center.addStretch()
            form = QFormLayout()
            form.setFormAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
            form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            form.setHorizontalSpacing(12)
            form.setVerticalSpacing(6)
            if title == "动作":
                center.addLayout(form)
                center.setAlignment(form, Qt.AlignHCenter)
            else:
                center.addLayout(form)
            center.addStretch()
            self.forms[title] = form
        self.form = self.forms["桌面"]
        self.library = self.button("", owner.open_library)
        self.form.addRow(self.library)
        self.number("size","大小",88,288,4)
        self.choice("placement","显示位置",PLACEMENT)
        self.check("hideFullscreen","其他应用全屏时隐藏桌面桌宠")
        self.number("budgetUsd","每日任务估算警戒线（美元）",0,100000,.1)
        self.form.addRow(self.button("移到鼠标所在屏幕",owner.recover))
        self.form.addRow(self.button("回到屏幕中间",owner.center_pet),self.button("唤醒或收起桌宠",owner.toggle))
        options = list(dict.fromkeys(("P","K","J",owner.config["shortcut"])))
        self.choice("shortcut","唤醒快捷键",[(f"Ctrl+Alt+{x}",x) for x in options])
        for k,t in (("snap","屏幕边缘吸附"),("automaticQuota","额度跨档时提示"),("trackCost","在回合起止读取账户估算用量"),
                    ("notifications","工作通知"),("sound","提示音"),("systemNotifications","启用系统通知")):
            self.check(k,t)
        self.form = self.forms["运动"]
        for k,t in (("roaming","空闲漫游"),("randomActions","随机角色动作"),("lockScreen","抛掷和漫游锁定当前屏幕")):
            self.check(k,t)
        for args in (("gravity","重力",100,3000,50),("rebound","弹性",.1,.94,.02),
                     ("friction","地面摩擦",.5,8,.25),("throwForce","甩出力度",.25,2,.05)):
            self.number(*args)
        self.form = self.forms["聊天"]
        self.check("chat","点击聊天")
        persona = QTextEdit()
        persona.setAcceptRichText(False)
        persona.setFixedHeight(68)
        self.field("persona", "人设", persona)
        persona.textChanged.connect(lambda: self.set_value("persona", persona.toPlainText()))
        self.number("rounds","发送给模型的最近轮数",0,50,1)
        self.check("chatImages","聊天时由模型选择配图")
        self.check("whisperImages","碎碎念先抽配图再说话")
        self.check("chatActions","聊天时允许模型点播动作")
        self.number("chatImageLimit","配图数量上限（0 为全部）",0,100,1)
        self.line("blockedWords","额外禁用词")
        self.check("localTime","允许使用本地时间")
        self.form = self.forms["模型"]
        self.choice("chatSource","对话来源",SOURCE)
        self.choice("whisperSource","碎碎念与梦话",WHISPER)
        self.model_rows["url"] = self.line("apiURL","API 基址（含 /v1）")
        self.model_rows["env"] = self.line("apiKeyEnv","密钥环境变量名（可选）")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.model_rows["password"] = self.pair("API 密钥", self.password, self.button("保存密钥",self.save_secret))
        self.model_rows["test"] = self.button("测试 API 连接（读取模型列表）", lambda: self.request_models("api"))
        self.form.addRow(self.model_rows["test"])
        for key,title,source in (("apiModel","聊天 API 模型","api"),("whisperApiModel","碎碎念 API 模型","api"),
                                 ("codexModel","聊天 Codex 模型","codex"),("whisperCodexModel","碎碎念 Codex 模型","codex")):
            field = QComboBox(editable=True)
            field.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            field.setMinimumWidth(100)
            field.setInsertPolicy(QComboBox.NoInsert)
            if source == "codex":
                field.lineEdit().setPlaceholderText("留空使用账户默认模型")
            self.fields[key] = field
            field.currentTextChanged.connect(lambda text,k=key: self.set_value(k,text))
            self.model_rows[key] = self.pair(title, field, self.button("选择", lambda s=source,k=key: self.request_models(s,k)))
        self.privacy = self.note("人设、消息和选用的上下文会发送给所选服务，使用量按账户规则计算。")
        self.model_status = self.note("")
        self.legacy_paths = legacy.assets()
        self.clean = self.button("清理旧版本地模型", self.clean_models)
        self.form.addRow(self.clean)
        if self.legacy_paths:
            self.clean.setText(f"将旧版本地模型移入回收站（{legacy.size(self.legacy_paths)/1048576:,.1f} MiB）")
        self.clean.setVisible(bool(self.legacy_paths))
        self.form = self.forms["环境"]
        self.line("weatherCity","城市名称")
        self.check("weatherEnabled","向 Open-Meteo 查询城市天气")
        self.note("手动查询或明确询问天气时按城市查询。人设限制优先，结果缓存一小时。")
        self.form = self.forms["声音与提醒"]
        self.check("dreams","允许梦话")
        self.check("whispers","空闲时碎碎念")
        self.number("minutes","间隔（分钟）",5,240,1)
        self.number("quietStart","安静开始（时）",0,23,1)
        self.number("quietEnd","安静结束（时）",0,23,1)
        for k,t in (("focus","专注模式"),("muted","静音"),("voiceChat","朗读对话与手动碎碎念")):
            self.check(k,t)
        self.choice("voiceName","音色",(("系统中文音色",""),))
        for k,t in (("voiceWhisper","朗读自动碎碎念"),("voiceNotice","朗读通知"),("voiceTodo","朗读待办")):
            self.check(k,t)
        self.number("volume","音量",0,1,.05)
        self.form = self.forms["动作"]
        for key,title in STATES:
            combo = QComboBox()
            combo.setMinimumWidth(180)
            combo.currentIndexChanged.connect(lambda i,k=key,c=combo: owner.mapping(k,c.currentData()) if i>=0 else None)
            self.form.addRow(title, combo)
            self.mapping_fields[key] = combo
        self.hd_toggle=self.check("fullResolution","桌面始终播放 2K 高清影片")
        self.hd_note=self.note("按角色保存画质。缺少高清轨道时使用标准画质，旧映射缺失时使用状态默认动画。")
        self.form=self.forms["高级"]
        from service_panel import ServicePanel
        self.services = ServicePanel(owner)
        self.form.addRow(self.services)
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        self.form.addRow(self.button("打开 Codex",lambda:QDesktopServices.openUrl(QUrl("codex://"))))
        self.form.addRow(self.button("浏览器舞台与本地接口",lambda:owner.web.open()))
        self.form.addRow(self.button("关闭本地接口并撤销访问",lambda:owner.web.close()))
        self.form.addRow(self.button("重载配置",owner.reload_profile))
        self.form.addRow(self.button("重新运行初次向导…",owner.open_wizard))
        self.form.addRow(self.button("新建独立伙伴窗口",owner.new_profile))
        self.model_result.connect(self.receive_models)
        self.voice_result.connect(self.receive_voices)
        self.tabs.currentChanged.connect(self.open_tab)
        self.refresh(True)

    def button(self, text, callback):
        btn = QPushButton(text)
        btn.setAutoDefault(False)
        btn.setSizePolicy(QSizePolicy.Maximum,QSizePolicy.Fixed)
        btn.clicked.connect(lambda: callback())
        return btn

    def field(self, key, title, widget):
        self.fields[key] = widget
        self.form.addRow(title, widget)
        return widget

    def pair(self,title,field,btn):
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0,0,0,0)
        row.addWidget(field, 1)
        row.addWidget(btn)
        self.form.addRow(title, w)
        return w

    def check(self,key,title):
        field = QCheckBox(title)
        self.fields[key] = field
        self.form.addRow(field)
        field.toggled.connect(lambda v: self.set_value(key,v))

    def number(self,key,title,low,high,step):
        field = QSpinBox() if isinstance(step,int) else QDoubleSpinBox()
        field.setRange(low,high)
        field.setSingleStep(step)
        field.setAlignment(Qt.AlignRight)
        field.setMinimumWidth(84)
        field.setMaximumWidth(100 if key=="budgetUsd" else 84)
        field.setKeyboardTracking(False)
        field.setButtonSymbols(QAbstractSpinBox.UpDownArrows)
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0,0,0,0)
        layout.addStretch()
        layout.addWidget(field)
        self.form.addRow(title,row)
        self.numeric_rows[key] = row
        self.fields[key] = field
        field.valueChanged.connect(lambda v: self.set_value(key,v))

    def line(self,key,title):
        field = self.field(key,title,QLineEdit())
        field.textEdited.connect(lambda v: self.set_value(key,v))
        return field

    def choice(self,key,title,items):
        field = self.field(key,title,QComboBox())
        field.setMaximumWidth(270 if key=="voiceName" else 190)
        for text,value in items:
            field.addItem(text,value)
        field.currentIndexChanged.connect(lambda i: self.set_value(key,field.itemData(i)) if i>=0 else None)

    def note(self,text):
        label = QLabel(text, wordWrap=True)
        label.setStyleSheet("color:palette(text);font-size:12px")
        self.form.addRow(label)
        return label

    def set_value(self,key,value):
        if self.owner.config.get(key) != value:
            self.owner.setting(key,value)

    def conditional(self):
        cfg = self.owner.config
        self.forms["聊天"].setRowVisible(self.numeric_rows["chatImageLimit"], bool(cfg["chatImages"]))
        self.fields["chatImageLimit"].setVisible(bool(cfg["chatImages"]))
        a,b = cfg["chatSource"],cfg["whisperSource"]
        api = "api" in (a,b)
        form = self.forms["模型"]
        for key,row in self.model_rows.items():
            visible = {"apiModel":a=="api","whisperApiModel":b=="api","codexModel":a=="codex",
                       "whisperCodexModel":b=="codex"}.get(key,api)
            form.setRowVisible(row,visible)
        form.setRowVisible(self.privacy,a!="off" or b in ("codex","api"))
        form.setRowVisible(self.model_status,bool(self.model_status.text()))
        form.setRowVisible(self.clean,bool(self.legacy_paths))

    def refresh(self, role_changed=False):
        cfg = self.owner.config
        self.fields["fullResolution"].setVisible(bool(self.owner.pet.film))
        self.hd_note.setVisible(bool(self.owner.pet.film))
        self.library.setText("角色库 · " + self.owner.character["name"])
        for key,w in self.fields.items():
            value = cfg.get(key)
            with QSignalBlocker(w):
                if isinstance(w,QCheckBox):
                    w.setChecked(bool(value))
                elif isinstance(w,QComboBox):
                    if w.isEditable():
                        if w.currentText()!=value: w.setEditText(value or "")
                    else:
                        w.setCurrentIndex(max(0,w.findData(value)))
                elif isinstance(w,QTextEdit):
                    if w.toPlainText()!=value: w.setPlainText(value or "")
                elif isinstance(w,QLineEdit):
                    if w.text()!=value: w.setText(value or "")
                else:
                    if w.value()!=value: w.setValue(value)
        for key,field in self.mapping_fields.items():
            with QSignalBlocker(field):
                if role_changed:
                    field.clear()
                    for name in ROWS: field.addItem(name,name)
                    for name in self.owner.pet.clips: field.addItem(name,"clip:"+name)
                value = cfg["mapping"][key]
                i = field.findData(value)
                field.setCurrentIndex(i if i>=0 else field.findData("clip:"+value))
        self.conditional()

    def show_front(self, tab=None):
        if tab is not None: self.tabs.setCurrentIndex(tab)
        self.refresh()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def open_tab(self,index):
        if index != 5 or self.voices_loaded: return
        self.voices_loaded = True
        def work():
            try: result = speech.voices()
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError): result = []
            self.voice_result.emit(result)
        threading.Thread(target=work,daemon=True).start()

    def receive_voices(self, voices):
        field = self.fields["voiceName"]
        with QSignalBlocker(field):
            for voice in voices:
                field.addItem(voice["name"]+" · "+voice["lang"],voice["id"])
            field.setCurrentIndex(max(0,field.findData(self.owner.config.get("voiceName",""))))

    def status(self,text):
        self.model_status.setText(text)
        self.conditional()

    def save_secret(self):
        try:
            cfg = self.owner.config
            connection,_,_ = endpoint(cfg)
            connection.close()
            base = urlsplit(cfg["apiURL"].strip())
            save_key(base.scheme+"://"+base.netloc, self.password.text())
            self.password.clear()
            self.status("已更新此服务的 Windows 凭据。")
        except (ValueError,OSError) as exc:
            self.status(str(exc))

    def request_models(self,source,key=""):
        self.model_sequence += 1
        generation = self.model_sequence
        cfg = dict(self.owner.config)
        self.status("正在读取模型列表…")
        def work():
            try: self.model_result.emit(generation,key,list_models(source,cfg),"")
            except Exception as exc: self.model_result.emit(generation,key,[],str(exc))
        threading.Thread(target=work,daemon=True).start()

    def receive_models(self,generation,key,models,error):
        if self.model_sequence!=generation: return
        self.status(error or f"已连接，读取到 {len(models)} 个模型。")
        if key and models and not self.model_rows[key].isHidden():
            field = self.fields[key]
            value = field.currentText()
            with QSignalBlocker(field):
                field.clear()
                field.addItems(models)
                field.setEditText(value)
            field.showPopup()

    def clean_models(self):
        if QMessageBox.question(self,"清理旧模型","将列出的旧模型及推理引擎移入 Windows 回收站？") != QMessageBox.Yes:
            return
        try:
            legacy.recycle(self.legacy_paths,int(self.winId()))
            self.legacy_paths = legacy.assets()
            self.status("旧模型已移入回收站。")
        except (OSError, ValueError) as exc:
            self.status(str(exc))
