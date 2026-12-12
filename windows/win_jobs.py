"""One serialized transfer queue shared by the library and the three settings panels."""
from collections import deque
import os
from pathlib import Path
import threading
import time
from urllib.error import URLError
from PySide6.QtCore import QObject, Signal, QTimer
from PySide6.QtWidgets import QWidget, QLabel, QPushButton, QProgressBar, QHBoxLayout, QVBoxLayout
from common import read, write
import characters as c
import distribution as dist
import win_catalog as catalog
import win_store as store


def size(n):
    return f'{n/1048576:.1f} MiB'


class Jobs(QObject):
    changed = Signal()
    assets = Signal(str)
    progress = Signal(str)
    completed = Signal(object,str)

    def __init__(self,owner):
        super().__init__(owner)
        self.owner=owner
        self.queue=deque()
        self.running=self.retry=None
        self.message=self.status=''
        self.stopping=''
        try: self.table=catalog.catalog()
        except Exception:
            self.table=catalog.bundled()
            self.message='本地目录有误，请检查角色更新。'
        self.progress.connect(self.report)
        self.completed.connect(self.finish)
        QTimer.singleShot(2500,self.daily)

    def daily(self):
        if not self.owner.config.get('manualOptInForDailyUpdates',False): return
        try:
            with store.locked():
                stamp=store.safe(c.support()/'updates/daily.json')
                if time.time()-read(stamp,{}).get('at',0)<86400: return
                c.put(stamp,dict(at=time.time()))
        except (ValueError,OSError):return
        self.check_app()
        self.check_roles()

    def check_roles(self):
        def apply(table):
            self.table=table
            self.assets.emit('')
            updates=[r['name'] for k,r in table.items() if store.installed(k) and c.version(r['version'])>c.version(store.installed(k))]
            return '可以更新 '+'、'.join(updates) if updates else '已安装的角色均为最新版本。'
        self.submit('检查角色更新',lambda:catalog.catalog(True),apply)

    def check_app(self):
        def show(info):
            self.assets.emit('')
            return ('可更新至 '+info['version']) if info['newer'] else '已是最新正式版。'
        self.submit('检查应用更新',lambda:catalog.app(True),show)

    def installed(self,role):
        o=self.owner
        if role==o.config.get('pendingPackRestore'):
            o.select_role(role)
        elif role==o.config['pack']:
            o.select_role(role,True)
        self.assets.emit(role)
        return '已校验并导入。'

    def download(self,k,kind,repair=False):
        r=self.table[k] if k!='app' else None
        a=r['components'][kind] if r else catalog.app()
        def run():
            store.safe(dist.file_for(a))
            path=dist.download(a,self.progress.emit)
            if self.stopping:
                if self.stopping=='cancel':path.unlink(missing_ok=True)
                raise ValueError('已停止下载')
            if not r:
                dest=store.safe(path.parent/a['file'])
                os.replace(path,dest)
                return dest
            role=store.import_file(path,r,kind,repair,self.progress.emit)
            path.unlink(missing_ok=True)
            return role
        def ready(path):
            self.assets.emit('')
            return '安装程序已验证，请确认后打开。'
        label=(r['name']+' · '+store.KINDS[kind]) if r else 'Windows 应用更新'
        self.submit(label,run,self.installed if r else ready,a)

    def submit(self,label,fn,done=None,asset=None):
        job=(label,fn,done,asset)
        if asset and any(item and item[3]==asset for item in [self.running,*self.queue]): return
        self.queue.append(job)
        self.start()
        self.changed.emit()

    def start(self):
        if self.running or not self.queue:return
        self.running=self.queue.popleft()
        self.status=self.stopping=''
        self.message=self.running[0]
        def work():
            try:
                with store.locked():
                    value=self.running[1]()
                error=''
            except URLError:
                value,error=None,'连接中断，已保留下载进度。请检查网络后重试。'
            except Exception as exc:
                value,error=None,(str(exc) if isinstance(exc,ValueError) else '操作失败，请检查资源、磁盘空间及权限。') or '校验失败，已保留原有资源。'
            self.completed.emit(value,error)
        threading.Thread(target=work,daemon=True).start()

    def report(self,text):
        self.status=text
        self.changed.emit()

    def finish(self,value,error):
        item,self.running=self.running,None
        self.status=''
        if self.stopping=='cancel' and error:
            self.message='已取消下载。'
            dist.file_for(item[3]).unlink(missing_ok=True)
        elif error:
            self.message=error
            if item[3]: self.retry=item
        else:
            if self.retry and self.retry[3]==item[3]:self.retry=None
            self.message=(item[2](value) if item[2] else '') or '操作已完成。'
        self.changed.emit()
        self.start()
        self.changed.emit()

    def control(self,mode):
        if mode in ('resume','discard') and self.retry:
            item,self.retry=self.retry,None
            if mode=='resume':
                self.queue.appendleft(item)
                self.start()
            else:
                store.safe(dist.file_for(item[3])).unlink(missing_ok=True)
                self.message='已放弃本次下载。'
        elif self.running and self.running[3] and mode in ('pause','cancel'):
            self.stopping=mode
            path=store.safe(dist.file_for(self.running[3]).with_suffix('.stop'))
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_text(mode,encoding='ascii')
        self.changed.emit()


class Feedback(QWidget):
    def __init__(self,jobs):
        super().__init__()
        self.jobs=jobs
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        row=QHBoxLayout()
        self.text=QLabel()
        self.text.setWordWrap(True)
        from PySide6.QtCore import Qt
        self.text.setTextFormat(Qt.PlainText)
        row.addWidget(self.text,1)
        self.buttons={}
        for key,label in [('pause','暂停'),('cancel','取消'),('resume','继续'),('discard','放弃')]:
            b=QPushButton(label)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _,k=key:jobs.control(k))
            row.addWidget(b)
            self.buttons[key]=b
        self.meter=QProgressBar()
        self.meter.setFixedHeight(6)
        self.meter.setTextVisible(False)
        layout.addLayout(row)
        layout.addWidget(self.meter)
        jobs.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        j=self.jobs
        busy=j.running and j.running[3]
        paused=j.retry and not j.running
        for k,b in self.buttons.items():
            b.setVisible(bool(busy if k in ('pause','cancel') else paused))
            b.setEnabled(not busy or (not j.stopping and not j.status.startswith('正在')))
        self.meter.setVisible(bool(busy))
        if busy:self.meter.setValue(int(float(j.status.split('%')[0])) if '%' in j.status else 0)
        note=f' · 排队 {len(j.queue)}' if j.queue else ''
        if paused:note+=' · '+j.retry[0]
        self.text.setText(j.message+note+('\n'+j.status if j.status else ''))
