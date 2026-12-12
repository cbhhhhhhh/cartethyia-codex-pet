"""Windows implementation of the three 0.4.3 management pages."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys

from PySide6.QtCore import Qt, QUrl, QTimer
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout,
                               QFileDialog, QTabWidget, QComboBox, QCheckBox, QLineEdit, QMessageBox)
from common import ROOT, read
from movie_library import button, row, STYLE
from win_jobs import Feedback, size
import characters as c
import distribution as dist
import legacy
import vault
import win_catalog as catalog
import win_store as store

HEALTH=['审批事件','插件注册','本地事件接口','桌宠后台','系统通知','聊天模型','角色资源','近期事件']


def section(layout,title):
    layout.addSpacing(7)
    layout.addWidget(QLabel('<b>'+title+'</b>'))
    wrap=QWidget()
    wrap.setObjectName('resource')
    layout.addWidget(wrap)
    box=QVBoxLayout(wrap)
    box.setContentsMargins(12,10,12,10)
    box.setSpacing(9)
    return box


def note(text):
    w=QLabel(text)
    w.setStyleSheet('color:#667080;font-size:12px')
    w.setWordWrap(True)
    return w


def clear(layout):
    while layout.count():
        child=layout.takeAt(0)
        if child.widget():child.widget().deleteLater()
        elif child.layout():clear(child.layout())


class ServicePanel(QWidget):
    def __init__(self,owner):
        super().__init__()
        self.owner,self.jobs=owner,owner.jobs
        self.report={}
        self.setStyleSheet(STYLE+"""
        QTabWidget#management::pane{border:0}
        QTabWidget#management::tab-bar{alignment:center}
        QTabWidget#management QTabBar::tab{padding:6px 17px;border-radius:6px;background:#ececef}
        QTabWidget#management QTabBar::tab:selected{color:white;background:#087afa}
        """)
        body=QVBoxLayout(self)
        body.setContentsMargins(0,0,0,0)
        self.tabs=QTabWidget()
        self.tabs.setObjectName('management')
        self.pages=[]
        for title in ['存储与更新','数据迁移','连接诊断']:
            w=QWidget()
            self.tabs.addTab(w,title)
            page=QVBoxLayout(w)
            page.setContentsMargins(6,10,6,0)
            self.pages.append(page)
        body.addWidget(self.tabs)
        self.feedback=Feedback(self.jobs)
        body.addWidget(self.feedback)
        self.build_transfer()
        self.build_health()
        self.jobs.assets.connect(self.refresh)
        self.tabs.currentChanged.connect(self.refresh)

    def showEvent(self,event):
        super().showEvent(event)
        self.refresh()

    def refresh(self,*_):
        if not self.isVisible():return
        idx=self.tabs.currentIndex()
        if idx==0:self.storage()
        elif idx==1:self.profiles()
        elif idx==2 and not self.jobs.running:self.diagnose()

    def storage(self):
        page=self.pages[0]
        clear(page)
        box=section(page,'应用更新')
        icon=QLabel()
        icon.setPixmap(QIcon(str(ROOT/'art/cartethyia.ico')).pixmap(38,38))
        row(box,icon,'<b>Codex Pet Plus</b><br>Windows 0.4.3 · x64',None,
            button('检查更新',self.jobs.check_app),button('发行说明',lambda:QDesktopServices.openUrl(
                QUrl(f'https://github.com/{c.REPO}/releases'))))
        daily=QCheckBox('启动时检查正式版更新，每天最多一次')
        daily.setChecked(bool(self.owner.config.get('manualOptInForDailyUpdates')))
        daily.clicked.connect(lambda v:self.owner.setting('manualOptInForDailyUpdates',v))
        box.addWidget(daily)
        try:info=catalog.app()
        except Exception:
            info=None
            box.addWidget(note('更新目录校验失败，请重新检查。'))
        if info:
            box.addWidget(note(info['notes']))
            if info['newer']:
                file=dist.cache_dir()/info['file']
                if file.is_file():
                    box.addWidget(button('打开已验证的安装器',lambda:self.open_app(info,file)))
                else:
                    box.addWidget(button('下载并校验 '+info['version']+' · '+size(info['bytes']),
                                         lambda:self.jobs.download('app','exe')))
        roles=section(page,'已安装的伙伴')
        partial=[]
        for k,r in self.jobs.table.items():
            ver=store.installed(k)
            if ver:
                items=[r['name'],ver,None]
                if c.version(ver)<c.version(r['version']):
                    items.append(button('更新至 '+r['version'],lambda key=k:self.jobs.download(key,'standard')))
                paths=[c.latest_root(k),c.base_path(k)/'parts'/ver,c.support()/'film-2k'/k/ver]
                row(roles,*items,size(legacy.size(paths)),button('管理',lambda key=k:self.manage(key)))
            for kind,a in r['components'].items():
                part=dist.file_for(a)
                if part.exists() and not (self.jobs.running and self.jobs.running[3]==a):
                    partial.append((k,kind,part))
        row(roles,button('检查已安装角色的更新',self.jobs.check_roles),None)
        if self.jobs.queue or partial:
            q=section(page,'下载队列')
            for task in self.jobs.queue:
                row(q,task[0],None,button('移出队列',lambda j=task:self.dequeue(j)))
            for k,kind,part in partial:
                row(q,self.jobs.table[k]['name']+' · '+store.KINDS[kind]+' · 未完成',None,
                    button('继续',lambda key=k,t=kind:self.jobs.download(key,t)),
                    button('取消',lambda p=part:self.cancel(p)))
        inv=store.inventory()
        builtin=legacy.size([c.bundled()])
        box=section(page,'存储空间')
        for name,n in [('应用与运行资源（不含内置角色）',legacy.size([ROOT])-builtin if (ROOT/'windows-build.json').exists() else 0),
                       ('内置卡提（只读）',builtin),('外置标准资源',max(0,inv['standard']-builtin)),
                       ('高清原片与便携 2K',inv['hd']),('个人档案',inv['profiles'])]:
            row(box,name,None,size(n))
        row(box,'网页舞台',None,'与标准画质共用')
        b=button('清理…',self.clean)
        b.setEnabled(inv['cache']>0 and not self.jobs.running)
        row(box,'下载缓存',None,size(inv['cache']),b)
        row(box,button('检查可回收的旧版资源…',self.retire),None)
        box.addWidget(note('可用空间 '+size(shutil.disk_usage(c.support()).free)+'。移除角色会保留个人资料。回收站内的文件仍占用磁盘。'))
        page.addStretch()

    def open_app(self,info,file):
        if QMessageBox.question(self,'更新应用','已验证 Windows '+info['version']+'。现在打开安装器？')==QMessageBox.Yes:
            try:store.launch_asset(info,file)
            except Exception: QMessageBox.warning(self,'无法打开','安装包或签名记录发生变化，请重新下载。')

    def manage(self,key):
        self.owner.open_library()
        self.owner.library.refresh(key)

    def dequeue(self,task):
        if task in self.jobs.queue:self.jobs.queue.remove(task)
        self.jobs.changed.emit()
        self.storage()

    def cancel(self,path):
        if path in store.cache_files() and not self.jobs.running:
            store.safe(path).unlink(missing_ok=True)
        self.storage()

    def clean(self):
        paths=store.cache_files()
        if QMessageBox.question(self,'清理 '+size(legacy.size(paths))+' 下载缓存？',
          '将移除未完成的分片和已下载的应用安装包，保留已安装角色、聊天和设置。')!=QMessageBox.Yes:return
        def run():
            for path in set(paths)&set(store.cache_files()):store.safe(path).unlink(missing_ok=True)
        self.jobs.submit('清理缓存',run,lambda _:self.storage())

    def retire(self):
        def found(paths):
            if not paths:return '没有可安全回收的旧包。其他伙伴窗口打开时会推迟清理。'
            if QMessageBox.question(self,'回收旧资源',f'将已核对的新版本对应的 {len(paths)} 份旧资源移入回收站？\n共 {size(legacy.size(paths))}，个人资料和备份会保留。')==QMessageBox.Yes:
                def remove():
                    store.require(set(paths)<=set(store.cleanup_candidates()),'资源状态已改变，请重试')
                    legacy.recycle_verified(paths)
                self.jobs.submit('回收旧资源',remove,lambda _:self.storage())
            return '已检查旧资源。'
        self.jobs.submit('检查旧包、配图引用与可播放性',store.cleanup_candidates,found)

    def build_transfer(self):
        page=self.pages[1]
        box=section(page,'导出本地备份')
        self.profile=QComboBox()
        self.role=QComboBox()
        self.profile.currentTextChanged.connect(self.range)
        row(box,'来源档案',None,self.profile)
        row(box,'角色范围',None,self.role)
        grid=QGridLayout()
        self.flags={}
        for n,(key,title) in enumerate(zip('settings persona model memory history images tasks'.split(),
                                         '通用偏好 人设与动作 模型偏好 近期记忆 完整聊天 图片附件 全局待办'.split())):
            b=QCheckBox(title)
            b.setChecked(True)
            self.flags[key]=b
            grid.addWidget(b,n//3,n%3)
        box.addLayout(grid)
        box.addWidget(note('备份未加密，请检查对话、人设、待办和图片中的私人信息。不导出凭据设置、Codex 会话或角色动画。'))
        self.export=button('导出 .petbackup…',self.backup)
        row(box,self.export,None)
        box=section(page,'恢复到新档案')
        row(box,button('选择备份并检查…',self.inspect),None)
        self.preview=QWidget()
        pane=QVBoxLayout(self.preview)
        self.summary=QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.PlainText)
        pane.addWidget(self.summary)
        self.target=QLineEdit()
        self.target.setPlaceholderText('新档案名称')
        self.tasks=QCheckBox('将待办合入本机，跳过重复项')
        self.restore=button('恢复到新档案',self.import_backup,True)
        row(pane,self.target,self.restore)
        pane.addWidget(self.tasks)
        self.warning=note('')
        pane.addWidget(self.warning)
        self.target.textChanged.connect(self.conflict)
        box.addWidget(self.preview)
        self.preview.hide()
        self.opened=button('打开已恢复的伙伴',self.open_restored)
        box.addWidget(self.opened)
        self.opened.hide()
        box.addWidget(note('新档案使用英文、数字、短横线或下划线。角色缺失时先用卡提，原有资料独立保存。新电脑需要重新选择模型凭据。'))
        page.addStretch()

    def profiles(self):
        self.profile.clear()
        self.profile.addItems(sorted(p.parent.name for p in (c.support()/'profiles').glob('*/config.json')
                                     if vault.PROFILE.fullmatch(p.parent.name)))
        self.profile.setCurrentText(self.owner.profile)
        self.range()

    def range(self,*_):
        self.role.clear()
        name=self.profile.currentText()
        self.export.setEnabled(bool(name))
        if not name:return
        folder=vault.profile(name)
        self.role.addItem('全部角色','*')
        for k in vault.known(folder,read(folder/'config.json',{})):
            self.role.addItem(self.jobs.table.get(k,{}).get('name',k),k)

    def backup(self):
        name,role=self.profile.currentText(),self.role.currentData()
        flags=','.join(k for k,v in self.flags.items() if v.isChecked())
        if not flags:
            QMessageBox.information(self,'导出','请选择备份内容')
            return
        path,_=QFileDialog.getSaveFileName(self,'导出未加密备份',name+'.petbackup','备份 (*.petbackup)')
        if path:self.jobs.submit('正在导出',lambda:vault.export(name,role,flags,Path(path)),lambda _:'备份已完成并通过校验。')

    def inspect(self):
        path,_=QFileDialog.getOpenFileName(self,'检查本地备份','','备份 (*.petbackup)')
        if not path:return
        self.preview.hide()
        self.opened.hide()
        def checked(pair):
            data,self.backup_digest=pair
            self.source=Path(path)
            self.summary.setText(data['profile']+' · '+'、'.join(data['roles'])+
                f"\n{data['messages']} 轮聊天，{data['tasks']} 项待办")
            self.tasks.setVisible(data['tasks']>0)
            self.tasks.setChecked(False)
            self.target.clear()
            self.conflict()
            self.preview.show()
            return '校验通过，请核对内容。'
        self.jobs.submit('检查备份',lambda:(vault.summary(vault.inspect(Path(path))[0]),c.digest(Path(path))),checked)

    def conflict(self,*_):
        name=self.target.text().strip()
        valid=bool(re.fullmatch('[a-zA-Z0-9_-]{1,32}',name)) and not os.path.isreserved(name)
        used=valid and vault.profile(name).exists()
        self.warning.setText('此名称已使用，请选择其他名称。' if used else '' if valid else '请输入有效的档案名称。')
        self.restore.setEnabled(valid and not used)

    def import_backup(self):
        name,merge=self.target.text().strip(),self.tasks.isChecked()
        src,digest=self.source,self.backup_digest
        def restore():
            store.require(c.digest(src)==digest,'备份已变化，请重新检查')
            result=vault.restore(src,name,merge)
            path=vault.profile(name)/'config.json'
            cfg=c.read(path)
            cfg.update(chatSource='off',whisperSource='off',pendingProviderChoice=True)
            c.put(path,cfg)
            return result
        def ready(result):
            self.restored=name
            self.preview.hide()
            self.opened.setText('打开已恢复的伙伴 · '+name)
            self.opened.show()
            self.profiles()
            return '已恢复。聊天通道需在本机重新确认。'
        self.jobs.submit('恢复新档案',restore,ready)

    def open_restored(self):
        subprocess.Popen([str(ROOT/'Cartethyia.exe'),'--profile',self.restored])

    def build_health(self):
        page=self.pages[2]
        box=section(page,'本机检查')
        self.checks={}
        for key in HEALTH:
            label=note('尚未验证')
            label.setMinimumWidth(260)
            label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.checks[key]=label
            row(box,key,None,label)
        self.save=button('保存脱敏报告…',self.save_report)
        self.save.setEnabled(False)
        self.scan=button('重新检测',self.diagnose)
        row(box,self.scan,self.save,None)
        box.addWidget(note('仅保存上方状态与应用版本，不包含任务、项目路径、对话或密钥。近期没有任务时，审批事件可能尚未验证。'))
        box=section(page,'处理建议')
        row(box,button('演示本地互动',lambda:self.owner.pet.play(next(iter(self.owner.pet.clips),'waving'))),
            button('重启事件服务',self.restart),button('重新连接 Codex…',self.owner.open_wizard),None)
        row(box,button('检查系统通知权限',lambda:QDesktopServices.openUrl(QUrl('ms-settings:notifications'))),
            button('管理角色资源…',self.owner.open_library),button('打开模型设置…',lambda:self.owner.open_settings(3)),None)
        box.addWidget(note('重新连接将打开配置向导。请在 Codex 的 Hooks 设置中审阅命令。模型连接测试由你手动触发，可能产生用量。'))
        page.addStretch()

    def restart(self):
        broker=self.owner.broker
        broker.close()
        broker.process=broker.pid=None
        broker.ensure()
        broker.timer.start()
        QTimer.singleShot(1600,self.diagnose)

    def diagnose(self):
        o=self.owner
        alive=bool(o.broker.pid and o.broker.process and o.broker.process.poll() is None)
        role=o.config['pack']
        connected=alive and o.broker.socket.isValid()
        self.save.setEnabled(False)
        def complete(data):
            data['桌宠后台']=('正常','运行中') if alive else ('故障','请重启事件服务')
            data['系统通知']=('尚未验证','请检查系统通知权限') if o.config['notifications'] else ('未启用','设置中已关闭')
            data['聊天模型']=('尚未验证','已配置，未联网测试') if o.config['chat'] else ('未启用','')
            self.report={k:' · '.join(filter(None,data[k])) for k in HEALTH}
            for k,v in self.report.items():self.checks[k].setText(v)
            self.save.setEnabled(True)
            return '已完成本机检查。'
        self.jobs.submit('正在校验角色、插件和服务…',lambda:store.diagnose(role,o.folder,connected),complete)

    def save_report(self):
        file,_=QFileDialog.getSaveFileName(self,'保存脱敏报告','PetPlus-0.4.3.json','JSON (*.json)')
        if file:c.put(Path(file),dict(version=catalog.PLAYER,rows=self.report))
