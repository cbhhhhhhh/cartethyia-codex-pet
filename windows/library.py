from PySide6.QtWidgets import QComboBox,QFormLayout,QWizard,QWizardPage
import roles
from movie_library import CharacterLibrary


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
