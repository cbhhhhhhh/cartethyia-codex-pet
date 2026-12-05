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

class CharacterLibrary(QDialog):
    finished_job=Signal(str,str,object,str)
    meter=Signal(int,int)
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        self.setWindowTitle("Codex Pet Plus · 角色库")
        self.resize(660,485)
        self.busy=False
        self.cancel=threading.Event()
        self.details={e["id"]:e for e in read(ROOT/"characters/catalog/roles.json",[])}
        self.catalog=roles.catalog()
        self.large=None
        v=QVBoxLayout(self)
        row=QHBoxLayout();v.addLayout(row,1)
        self.list=QListWidget();row.addWidget(self.list,1)
        side=QVBoxLayout();row.addLayout(side,2)
        self.title=QLabel();self.description=QLabel(wordWrap=True)
        self.preview=Preview();self.actions=QComboBox()
        for w in (self.title,self.description,self.preview,self.actions):side.addWidget(w)
        self.controls=[]
        def line(items):
            r=QHBoxLayout();v.addLayout(r)
            buttons=[]
            for label,callback in items:
                w=QPushButton(label);r.addWidget(w);w.clicked.connect(callback);buttons.append(w);self.controls.append(w)
            return buttons
        self.edition,self.hd,self.master=line([("使用经典版",self.toggle_edition),("高清预览",self.open_hd),("保存透明 MOV 原片…",self.save_master)])
        self.importer,self.update_btn,self.use=line([("导入本地角色包…",self.import_file),("检查角色更新",self.check_update),("切换到",self.activate)])
        self.keep,self.stop=line([("继续使用卡提",self.keep_cart),("取消下载",self.cancel.set)])
        self.feedback=QLabel(wordWrap=True);v.addWidget(self.feedback)
        self.progress=QProgressBar();v.addWidget(self.progress);self.progress.hide()
        self.actions.currentIndexChanged.connect(self.start_preview)
        self.list.currentItemChanged.connect(self.selection_changed)
        self.finished_job.connect(self.complete);self.meter.connect(self.progressed)
        self.refresh(owner.config.get("pendingPackRestore") or owner.config["pack"])
    def selection(self):
        item=self.list.currentItem()
        return item.data(Qt.UserRole) if item else ""
    def refresh(self,selected):
        self.installed=roles.available()
        self.list.blockSignals(True);self.list.clear()
        for k in dict.fromkeys([*self.installed,*self.catalog]):
            local=k in self.installed
            info=roles.info(k) if local else {**self.details.get(k,{}),**self.catalog[k]}
            item=QListWidgetItem(info.get("name",k)+("　已安装" if local else "　可下载"))
            if info.get("cover"):
                item.setIcon(QIcon(str((characters.root(k) if local else ROOT/"characters/catalog")/info["cover"])))
            item.setData(Qt.UserRole,k);self.list.addItem(item)
            if selected==k:self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        if not self.selection():self.list.setCurrentRow(0)
        self.selection_changed()
    def selection_changed(self,*_):
        k=self.selection()
        if not k:return
        self.preview.dispose()
        self.local=k in self.installed
        self.base=characters.root(k)
        info=roles.info(k) if self.local else {**self.details.get(k,{}),**self.catalog[k]}
        self.title.setText(info["name"]+"  "+info.get("nameEN","")+"  "+info.get("version",""))
        self.description.setText(info.get("description",""))
        self.book=read(self.base/"pet-plus.json",{})
        self.actions.blockSignals(True);self.actions.clear()
        titles=list(self.book.get("clips",{}))
        self.actions.addItems(titles or (ROWS if self.local else []));self.actions.blockSignals(False)
        self.actions.setVisible(self.local)
        self.new_version=""
        latest=characters.latest_root(k)
        self.edition.setVisible(self.local and (characters.classic_root(k,latest)/characters.META).is_file())
        self.edition.setText("使用经典版" if self.base==latest else "切回新版")
        self.update_btn.setVisible(self.local and k in self.catalog)
        self.update_btn.setText("检查角色更新")
        self.stop.setVisible(self.busy)
        self.keep.setVisible(self.owner.config.get("pendingPackRestore")==k)
        self.feedback.setText("原角色的设置与记忆已保留。下载或导入后会自动恢复。" if self.keep.isVisible() else "")
        size=self.catalog.get(k,{}).get("bytes",0)/1048576
        self.use.setText(("当前角色" if self.owner.config["pack"]==k else "切换到"+info["name"]) if self.local else f"下载角色 · {size:.0f} MiB")
        self.use.setEnabled(not self.busy and (not self.local or k!=self.owner.config["pack"]))
        self.start_preview()
    def start_preview(self,*_):
        name=self.actions.currentText()
        self.spec=self.book.get("clips",{}).get(name,{})
        film=bool(self.spec.get("film"))
        self.master.setVisible(film);self.hd.setVisible(film)
        if film:
            exists=bool(film_assets.hd_folder(self.base))
            mb=film_assets.entries().get(self.selection(),{}).get("bytes",0)/1048576
            self.hd.setText("查看 2K 高清影片" if exists else f"获取 2K 高清影片 · {mb:.0f} MiB")
        if self.local and name:self.preview.source(self.base,self.book,name)
        elif not self.local:
            cover=self.details.get(self.selection(),{}).get("cover","")
            pix=QPixmap(str(ROOT/"characters/catalog"/cover)) if cover else QPixmap()
            self.preview.setPixmap(pix.scaled(188,188,Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def showEvent(self,event):
        super().showEvent(event)
        self.refresh(self.owner.config.get("pendingPackRestore") or self.selection() or self.owner.config["pack"])
    def hideEvent(self,event):
        self.preview.dispose()
        if self.large:self.large.close()
        super().hideEvent(event)
    def activate(self):
        k=self.selection()
        if self.local:self.owner.select_role(k);self.selection_changed()
        else:self.job("download",k)
    def keep_cart(self):
        self.owner.config.pop("pendingPackRestore",None);write(self.owner.cfgfile,self.owner.config);self.selection_changed()
    def toggle_edition(self):
        k=self.selection()
        characters.select_edition(k,self.base==characters.latest_root(k))
        if k==self.owner.config["pack"]:self.owner.select_role(k,reload=True)
        self.refresh(k)
    def check_update(self):
        self.job("update" if self.new_version else "check",self.selection())
    def open_hd(self):
        if not film_assets.hd_folder(self.base):self.job("hd",self.selection());return
        if self.large:self.large.close()
        self.large=QDialog(self);self.large.setWindowTitle(self.actions.currentText()+" · 2K")
        v=QVBoxLayout(self.large);preview=Preview(self.large,512);v.addWidget(preview);self.large.show()
        preview.source(self.base,self.book,self.actions.currentText(),True)
    def save_master(self):
        master=self.base/self.spec["film"]["master"]
        dest,_=QFileDialog.getSaveFileName(self,"保存透明 2K MOV 原片",master.name,"透明 MOV (*.mov)")
        if dest:
            try:shutil.copyfile(master,dest);self.feedback.setText("透明原片已保存。")
            except OSError as e:self.feedback.setText(str(e))
    def import_file(self):
        file,_=QFileDialog.getOpenFileName(self,"导入本地角色包","","角色包 (*.petpack)")
        if file:self.job("import",file)
    def progressed(self,done,total):
        self.progress.setRange(0,100 if total else 0)
        if total:self.progress.setValue(round(done*100/total))
        self.feedback.setText("正在核对角色、轨道与母片…" if not total or total==51 else f"正在下载 {done/1048576:.0f} / {total/1048576:.0f} MiB")
    def job(self,op,target):
        if self.busy:return
        self.busy=True;self.cancel.clear();self.list.setEnabled(False)
        for w in self.controls:w.setEnabled(False)
        self.stop.setVisible(op in ("download","hd","update"));self.stop.setEnabled(True)
        self.progress.show();self.progressed(0,0)
        def work():
            last=0.
            def notify(done,total):
                nonlocal last
                if self.cancel.is_set():raise InterruptedError("下载已取消，现有角色保持不变。")
                if time.monotonic()-last>.14 or done==total:self.meter.emit(done,total);last=time.monotonic()
            try:
                if op=="import":result=characters.install(Path(target))
                elif op=="hd":film_assets.download_hd(characters.latest_root(target),notify);result={}
                else:result=characters.update(target,op!="check",notify)
                self.finished_job.emit(op,target,result,"")
            except Exception as e:self.finished_job.emit(op,target,{},str(e))
        threading.Thread(target=work,daemon=True).start()
    def complete(self,op,target,result,error):
        self.busy=False;self.progress.hide();self.list.setEnabled(True)
        for w in self.controls:w.setEnabled(True)
        k=result.get("id",self.selection())
        if not error and op not in ("hd","check") and k==self.owner.config.get("pendingPackRestore"):
            self.owner.select_role(k)
        elif not error and op in ("update","import") and k==self.owner.config["pack"]:self.owner.select_role(k,reload=True)
        self.refresh(k)
        if error:self.feedback.setText(error);return
        if op=="check" and result["available"]!=result["current"]:
            self.new_version=result["available"];self.update_btn.setText("更新至 "+self.new_version)
        elif op=="hd":
            if self.owner.config["pack"]==target and self.owner.config.get("fullResolution"):self.owner.setting("fullResolution",True)
            self.open_hd()
        else:self.feedback.setText("已是最新版本。" if op=="check" else "角色包已核验并可用。")
