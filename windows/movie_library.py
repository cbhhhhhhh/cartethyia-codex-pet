"""Role library; each preview owns its decoder and timeline. Jobs never switch profiles until verified."""
from pathlib import Path
import shutil
import threading
import time
from PySide6.QtCore import Qt,QTimer,Signal
from PySide6.QtGui import QIcon,QPixmap
from PySide6.QtWidgets import (QComboBox,QDialog,QFileDialog,QHBoxLayout,QLabel,QListWidget,QListWidgetItem,
    QProgressBar,QPushButton,QVBoxLayout)
from common import ROOT,read,write
import roles
import characters
import film_assets
from film import Film
from pet import ROWS,COUNTS,Pet

class Preview(QLabel):
    def __init__(self,parent=None,side=188):
        super().__init__(parent)
        self.side=side
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(side,side)
        self.player=None
        self.rig=None
        self.sheet=QPixmap()
        self.spec=None
        self.timer=QTimer(self,timerType=Qt.PreciseTimer,interval=16)
        self.timer.timeout.connect(self.draw)
        self.started=0.
        self.name=""
    def dispose(self):
        self.timer.stop()
        if self.player:self.player.close()
        self.player=self.rig=None
        self.clear()
    def source(self,base,book,name,high=False):
        self.dispose()
        self.started=time.monotonic()
        self.name=name
        spec=book.get("clips",{}).get(name)
        self.spec=spec
        if spec and spec.get("film"):
            self.player=Film(base,book,max(48,round(self.side*self.devicePixelRatioF())),high,preview=True)
            self.player.set_visible(True)
            self.player.request(name,"preview")
        elif (base/"motion/rig.json").is_file():
            from rig import Rig
            self.rig=Rig(base)
        else:
            self.sheet=QPixmap(str(base/(spec["file"] if spec else read(base/"pet.json",{}).get("spritesheetPath","spritesheet.webp"))))
        self.timer.start()
        self.draw()
    def draw(self):
        if not self.isVisible():return
        now=time.monotonic()
        if self.player:
            if self.player.prepare(now):pix=self.player.present(now)
            elif self.pixmap().isNull():pix=self.player.poster
            else:return
        elif self.rig:
            pix=self.rig.frame(self.name if self.spec else "@"+self.name,False,self.started,-1,now,self.size())
        elif not self.sheet.isNull():
            elapsed=now-self.started
            if self.spec:
                w=self.sheet.width()//self.spec["frames"]
                pix=self.sheet.copy(Pet.frame_index(self.spec,elapsed)*w,0,w,self.sheet.height())
            else:
                row=ROWS.index(self.name) if self.name in ROWS else 0
                pix=self.sheet.copy(int(elapsed*8)%COUNTS[row]*192,row*208,192,208)
        else:return
        self.setPixmap(pix.scaled(self.side,self.side,Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def hideEvent(self,event):
        self.dispose()
        super().hideEvent(event)

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QWidget,QScrollArea,QMenu,QCheckBox,QMessageBox
from film import Deck
from win_jobs import Feedback,size
import win_store as store
import distribution
import legacy

STYLE = """
QDialog#library, QWidget#details {background:#ffffff;color:#24282e}
QWidget#rail {background:#f3f4f6;border-right:1px solid #e5e6ea}
QListWidget {background:transparent;border:0;outline:0}
QListWidget::item {border-radius:10px;padding:5px;color:#43474e}
QListWidget::item:selected {background:#d9e7fb;color:#16467f}
QLabel#stage {border-radius:15px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #f2f1ff,stop:1 #f3fbfc)}
QWidget#resource {border-radius:11px;background:#f5f6f8}
QPushButton {border:0;border-radius:6px;background:#e9eaed;padding:6px 12px}
QPushButton:hover {background:#dce5f2}
QPushButton#main {background:#087afa;color:white;font-weight:600}
QPushButton#main:disabled {background:#83b6fc;color:#e4efff}
QPushButton:disabled {color:#9ca4af}
QPushButton:pressed {background:#c6d5e9}
QScrollArea {border:none}
"""


def button(title,call,primary=False):
    b=QPushButton(title)
    b.setAutoDefault(False)
    if primary:b.setObjectName('main')
    b.clicked.connect(lambda:call())
    return b


def row(parent,*items):
    layout=QHBoxLayout()
    parent.addLayout(layout)
    for item in items:
        if item is None:layout.addStretch()
        else:layout.addWidget(QLabel(item) if isinstance(item,str) else item)
    return layout


class Sample(QDialog):
    def __init__(self,parent,path,title):
        super().__init__(parent)
        self.setWindowTitle(title+' · 实录')
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.view=QLabel()
        self.view.setFixedSize(416,416)
        QVBoxLayout(self).addWidget(self.view)
        self.deck=Deck(path,416,0,ROOT/'FilmDecode.exe')
        self.timer=QTimer(self,interval=12,timerType=Qt.PreciseTimer)
        self.begin=None
        self.timer.timeout.connect(self.draw)
        self.timer.start()

    def draw(self):
        now=time.monotonic()
        n=int((now-self.begin)*43) if self.begin else 0
        try:img=self.deck.image(n)
        except (ValueError,OSError):
            if self.begin:self.begin=None
            else:
                self.timer.stop()
                self.view.setText('实录解码失败，请检查 Windows 媒体功能包')
            return
        if img:
            if self.begin is None:self.begin=now
            self.view.setPixmap(QPixmap.fromImage(img))

    def done(self,result):
        self.timer.stop()
        self.deck.close()
        super().done(result)


class CharacterLibrary(QDialog):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        self.jobs=owner.jobs
        self.setObjectName('library')
        self.setStyleSheet(STYLE)
        self.setWindowTitle('角色库')
        self.resize(810,690)
        layout=QHBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        left=QWidget()
        left.setObjectName('rail')
        left.setFixedWidth(218)
        sidebar=QVBoxLayout(left)
        sidebar.setContentsMargins(14,14,12,14)
        row(sidebar,'<b style="font-size:17px">角色库</b>',None,button('↻',self.jobs.check_roles))
        self.list=QListWidget()
        self.list.setIconSize(QSize(44,44))
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.currentItemChanged.connect(self.selection_changed)
        sidebar.addWidget(self.list,1)
        row(sidebar,button('导入本地角色包…',self.import_file),None)
        row(sidebar,button('存储与更新…',self.storage),None)
        layout.addWidget(left)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        panel=QWidget()
        panel.setObjectName('details')
        scroll.setWidget(panel)
        layout.addWidget(scroll,1)
        body=QVBoxLayout(panel)
        body.setContentsMargins(20,18,20,16)
        body.setSpacing(11)
        self.heading=QLabel()
        self.version=QLabel()
        row(body,self.heading,None,self.version)
        self.description=QLabel()
        self.description.setTextFormat(Qt.PlainText)
        self.description.setWordWrap(True)
        body.addWidget(self.description)
        self.preview=Preview(side=204)
        self.preview.setFixedHeight(216)
        self.preview.setObjectName('stage')
        body.addWidget(self.preview)
        self.discovery=QWidget()
        remote=QVBoxLayout(self.discovery)
        remote.setContentsMargins(0,3,0,0)
        remote.setSpacing(14)
        self.watch=button('观看实录',self.sample)
        row(remote,'51 段动画',None,'12 项点播 · 16 向注视',self.watch)
        remote.addWidget(QLabel('标准版包含全部动作与插画。2K 原片可稍后添加，网页舞台共用标准轨。'))
        self.capacity=QLabel()
        self.capacity.setStyleSheet('color:#687384')
        remote.addWidget(self.capacity)
        self.download=button('下载角色包',self.fetch_role,True)
        self.keep=button('继续使用卡提',self.keep_cart)
        row(remote,self.download,self.keep,None)
        body.addWidget(self.discovery)
        self.localPanel=QWidget()
        pane=QVBoxLayout(self.localPanel)
        pane.setContentsMargins(0,0,0,0)
        pane.setSpacing(10)
        self.actions=QComboBox()
        self.actions.setMinimumWidth(155)
        self.actions.currentIndexChanged.connect(self.start_preview)
        self.hd=button('预览 2K 高清',self.open_hd)
        row(pane,'动作预览',self.actions,self.hd,None)
        self.resources=QWidget()
        self.resources.setObjectName('resource')
        grid=QVBoxLayout(self.resources)
        self.standard=QLabel()
        self.stdsize=QLabel()
        self.update=button('更新',lambda:self.jobs.download(self.selection(),'standard'))
        row(grid,self.standard,None,self.stdsize,self.update)
        self.track={}
        self.quality=QCheckBox('桌面使用')
        self.quality.clicked.connect(lambda v:self.owner.setting('fullResolution',v))
        for k in ('portable','hd'):
            label=QLabel()
            b=button('下载',lambda kind=k:self.component(kind))
            self.track[k]=(label,b)
            row(grid,store.KINDS[k],self.quality if k=='portable' else button('导出…',self.save_master),None,label,b)
        self.export=grid.itemAt(2).layout().itemAt(1).widget()
        row(grid,'网页舞台',None,'已就绪 · 共用标准轨，不另占空间')
        pane.addWidget(self.resources)
        self.activate_button=button('',self.activate,True)
        self.check=button('检查更新',self.jobs.check_roles)
        self.more=QPushButton('更多  ')
        self.more.setAutoDefault(False)
        menu=QMenu(self.more)
        menu.addAction('从 0.4.2 目录提取透明 MOV…',self.extract_old)
        self.fix=menu.addAction('重新下载标准资源',lambda:self.jobs.download(self.selection(),'standard',True))
        self.forget=menu.addAction('移除此角色…',lambda:self.component('standard'))
        self.more.setMenu(menu)
        row(pane,self.activate_button,self.check,None,self.more)
        body.addWidget(self.localPanel)
        body.addStretch()
        self.feedback_box=Feedback(self.jobs)
        self.feedback=self.feedback_box.text
        body.addWidget(self.feedback_box)
        self.cards={r['id']:r for r in read(ROOT/'characters/catalog/roles.json',[])}
        self.jobs.assets.connect(lambda k:self.refresh(k or self.selection()))
        self.jobs.changed.connect(self.enabled)
        self.refresh(owner.config.get('pendingPackRestore') or owner.config['pack'])

    def selection(self):
        item=self.list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def refresh(self,selected):
        local=roles.available()
        self.list.blockSignals(True)
        self.list.clear()
        current=self.owner.config['pack']
        for label,keys in [('已安装',local),('可下载',[k for k in self.cards if k not in local])]:
            if not keys: continue
            head=QListWidgetItem(f'{label} · {len(keys)}',self.list)
            head.setFlags(Qt.NoItemFlags)
            for k in keys:
                m=roles.info(k) if k in local else self.cards[k]
                base=characters.root(k) if k in local else ROOT/'characters/catalog'
                icon=QIcon(str(base/m['cover'])) if m['cover'] else QIcon()
                detail=('v'+m['version'] if m['version'] else '本机') if k in local else size(self.jobs.table[k]['components']['standard']['bytes'])
                mark='   ✓' if current==k else ('   ↓' if k not in local else '')
                item=QListWidgetItem(icon,m['name']+mark+'\n'+detail,self.list)
                item.setData(Qt.UserRole,k)
                if k==selected:self.list.setCurrentItem(item)
        if not self.selection(): self.list.setCurrentRow(1)
        self.list.blockSignals(False)
        self.selection_changed()

    def enabled(self):
        busy=bool(self.jobs.running)
        self.more.setEnabled(not busy)
        self.check.setEnabled(not busy)
        self.activate_button.setEnabled(self.selection()!=self.owner.config['pack'] and
            not (busy and not self.jobs.running[3]))
        for _,b in self.track.values():
            if b.text().startswith('移除'):b.setEnabled(not busy)

    def selection_changed(self,*_):
        import html
        k=self.selection()
        if not k:return
        self.preview.dispose()
        self.local=k in roles.available()
        self.base=characters.root(k) if self.local else ROOT/'characters/catalog'
        m=roles.info(k) if self.local else self.cards[k]
        self.info=m
        self.heading.setText('<b style="font-size:21px">'+html.escape(m['name'])+'</b>  <span style="color:#79818c">'+html.escape(m['nameEN'])+'</span>')
        self.version.setText('v'+(m['version'] if self.local else self.jobs.table[k]['version']))
        self.description.setText(m['description'])
        self.description.setToolTip(m['persona'])
        self.discovery.setVisible(not self.local)
        self.localPanel.setVisible(self.local)
        r=self.jobs.table.get(k)
        if not self.local:
            self.preview.setPixmap(QPixmap(str(self.base/m['cover'])).scaled(200,200,Qt.KeepAspectRatio,Qt.SmoothTransformation))
            spec=r['components']['standard']
            self.capacity.setText('下载量 '+size(spec['bytes']))
            restore=k==self.owner.config.get('pendingPackRestore')
            self.keep.setVisible(restore)
            self.download.setText('修复角色' if k in characters.unavailable else '继续下载' if distribution.file_for(spec).exists() else ('下载并恢复' if restore else '下载角色包'))
            return
        self.book=read(self.base/'pet-plus.json',{})
        self.actions.blockSignals(True)
        self.actions.clear()
        self.actions.addItems([x['title'] for x in read(self.base/'repertoire.json',[])] or list(ROWS))
        self.actions.blockSignals(False)
        now=k==self.owner.config['pack']
        self.activate_button.setText('正在使用' if now else '切换到'+m['shortName'])
        for widget in (self.resources,self.check,self.more): widget.setVisible(bool(r))
        self.hd.setVisible(False)
        if r:
            self.standard.setText('标准画质 · 随应用安装' if k=='cartethyia' else '标准画质')
            self.stdsize.setText(size(legacy.size([self.base])))
            newer=characters.version(r['version'])>characters.version(m['version'])
            self.update.setVisible(newer)
            self.update.setText('更新至 '+r['version'])
            self.fix.setVisible(k!='cartethyia')
            self.forget.setVisible(k!='cartethyia')
            self.forget.setEnabled(not now)
            for kind,(text,b) in self.track.items():
                spec=r['components'][kind]
                folder=store.destination(r,kind)
                ok=folder.is_dir()
                text.setText(size(legacy.size([folder]) if ok else spec['bytes']))
                b.setText('移除…' if ok else ('继续' if distribution.file_for(spec).exists() else '下载'))
                b.setEnabled(not newer)
                if kind=='portable':
                    self.hd.setVisible(ok)
                    self.quality.setVisible(now and ok)
                    self.quality.setChecked(bool(self.owner.config.get('fullResolution')))
                else:self.export.setEnabled(ok)
        self.enabled()
        self.start_preview()

    def start_preview(self,*_):
        name=self.actions.currentText()
        if self.local and name:
            self.spec=self.book.get('clips',{}).get(name,{})
            self.preview.source(self.base,self.book,name)

    def showEvent(self,event):
        super().showEvent(event)
        self.refresh(self.owner.config.get('pendingPackRestore') or self.selection() or self.owner.config['pack'])

    def hideEvent(self,event):
        self.preview.dispose()
        if getattr(self,'movie',None) and self.movie.isVisible():self.movie.close()
        super().hideEvent(event)

    def sample(self):
        self.movie=Sample(self,self.base/(self.selection()+'.mp4'),self.info['name'])
        self.movie.setAttribute(Qt.WA_DeleteOnClose,False)
        self.movie.open()

    def fetch_role(self):
        key=self.selection()
        repair=key in characters.unavailable
        if repair and QMessageBox.question(self,'修复角色','原资源未通过校验，重新下载并保留旧目录副本？')!=QMessageBox.Yes:
            return
        self.jobs.download(key,'standard',repair)

    def activate(self):
        self.owner.select_role(self.selection())
        self.refresh(self.owner.config['pack'])

    def keep_cart(self):
        self.owner.config.pop('pendingPackRestore',None)
        write(self.owner.cfgfile,self.owner.config)
        self.selection_changed()

    def storage(self):
        self.owner.open_settings(7)
        self.owner.settings.services.tabs.setCurrentIndex(0)

    def open_hd(self):
        dlg=QDialog(self)
        dlg.setWindowTitle('便携 2K 高清 · '+self.actions.currentText())
        p=Preview(dlg,512)
        QVBoxLayout(dlg).addWidget(p)
        p.source(self.base,self.book,self.actions.currentText(),True)
        dlg.setAttribute(Qt.WA_DeleteOnClose)
        dlg.open()

    def save_master(self):
        path=store.pp.video(self.base,self.spec['film']['master'])
        name,_=QFileDialog.getSaveFileName(self,'导出透明原片',path.name,'MOV (*.mov)')
        if not name:return
        expected=characters.metadata(self.base)['components']['hd'][self.spec['film']['master']]
        def save():
            store.require(characters.digest(path)==expected,'原片校验失败')
            shutil.copyfile(path,name)
            store.require(characters.digest(Path(name))==expected,'导出失败')
        self.jobs.submit('导出透明 MOV',save,lambda _:'已导出透明 MOV 原片。')

    def import_file(self):
        name,_=QFileDialog.getOpenFileName(self,'导入本地角色包','','角色包与轨道 (*.petpack *.petpart)')
        if not name:return
        self.jobs.submit('导入本地资源',lambda:store.import_file(name,report=self.jobs.progress.emit),self.jobs.installed)

    def extract_old(self):
        folder=QFileDialog.getExistingDirectory(self,'选择 0.4.2 安装目录或原版角色目录')
        if not folder:return
        k=self.selection()
        src=Path(folder)
        if (src/'src/pets'/k).exists():src=src/'src/pets'/k
        self.jobs.submit('提取透明 MOV',lambda:store.install_old(src,self.jobs.table[k],True),self.jobs.installed)

    def component(self,kind):
        k=self.selection()
        r=self.jobs.table[k]
        target=store.destination(r,kind)
        if not target.is_dir():self.jobs.download(k,kind);return
        paths=[target]
        if kind=='standard':paths+=[store.destination(r,x) for x in ('portable','hd')]
        title='角色和全部附加轨道' if kind=='standard' else store.KINDS[kind]
        if QMessageBox.question(self,'移除资源',f'将{r["name"]}的{title}（{size(legacy.size(paths))}）移入回收站？\n保留人设、偏好、记忆和聊天。')!=QMessageBox.Yes:return
        current=self.owner.config['pack']
        if kind=='portable' and current==k:self.owner.setting('fullResolution',False)
        self.preview.dispose()
        def removed(_):
            self.jobs.assets.emit(k)
            return '已移除，个人资料已保留。'
        self.jobs.submit('移除'+title,lambda:store.remove(r,kind,current),removed)
