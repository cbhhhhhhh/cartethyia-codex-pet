"""Window and independent preview players for the cross-platform H.264 editions."""
import math
import os
from pathlib import Path
import random
import subprocess
import tempfile
import time
from collections import OrderedDict
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage,QPixmap,QTransform
from film_timeline import Request,Position,Timeline
from film_assets import hd_folder

class Deck:
    def __init__(self,path,side,frames,decoder):
        self.side=side
        self.length=side*side*4
        self.frames=frames
        # Separate seek positions, shared delete access. Windows removes the
        # cache when the final handle closes, including abrupt GUI exits.
        writer=tempfile.NamedTemporaryFile(prefix="pet-film-",suffix=".bgra",buffering=0,delete=True)
        self.file=os.fdopen(os.open(writer.name,os.O_RDONLY|os.O_BINARY|os.O_TEMPORARY),"rb",buffering=0)
        self.error=tempfile.TemporaryFile()
        try:
            self.child=subprocess.Popen([str(decoder),str(path.resolve()),str(side)],stdout=writer,stderr=self.error,
                    stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        except BaseException:
            self.file.close();self.error.close();writer.close();raise
        finally:
            writer.close()
        self.born=time.monotonic()

    def image(self,n):
        # Read through a separate file handle/view. Seeking the handle inherited
        # by the decoder would also move the writer's file position on Windows.
        end=(n+1)*self.length
        written=os.fstat(self.file.fileno()).st_size
        code=self.child.poll()
        if code is not None and written<end:written=os.fstat(self.file.fileno()).st_size
        if written<end:
            if code is not None or (not written and time.monotonic()-self.born>12):
                self.error.seek(0)
                reason=self.error.read(360).decode("utf-8",errors="replace").strip()
                raise ValueError("Windows 媒体组件未能解码轨道。请检查标准画质资源或 Windows 媒体功能包。 "+(reason or f"reader={code}, frame={n}, bytes={written}/{end}"))
            return None
        off=n*self.length
        self.file.seek(off)
        data=self.file.read(self.length)
        if len(data)!=self.length:return None
        return QImage(data,self.side,self.side,self.side*4,QImage.Format_ARGB32_Premultiplied).copy()

    def close(self):
        if self.child.poll() is None:
            self.child.terminate()
            self.child.wait(timeout=5)
        self.file.close()
        self.error.close()

class Film:
    def __init__(self,base,library,side=160,high=False,decoder=None,preview=False):
        self.base=base
        self.clips=library["clips"]
        self.states=library["states"]
        self.timeline=Timeline(self.clips,self.states["idle"])
        self.gaze={v["film"]["gazeIndex"]:k for k,v in self.clips.items() if "gazeIndex" in v["film"]}
        self.ids={v["film"]["id"]:k for k,v in self.clips.items()}
        self.side=side
        self.decoder=decoder or Path(__file__).resolve().parents[1]/"FilmDecode.exe"
        self.decks=OrderedDict()
        self.high=hd_folder(base) if high else None
        self.preview=preview
        self.image=QPixmap(str(base/self.clips[self.timeline.idle.key]["poster"]))
        self.poster=self.image
        self.mask=None
        self.mask_key=""
        self.visible=False
        self.rest=0.
        self.deadline=0.
        self.direction=None
        self.look_after=0.
        self.pending=None
        self.failed=set()
        self.error=""
        self.serial=0

    def close(self):
        for d in self.decks.values():d.close()
        self.decks.clear()
        self.pending=None

    def set_visible(self,visible):
        if self.visible==visible:return
        self.visible=visible
        if not visible:
            self.close()
            self.direction=self.look_after=None
            if self.timeline.wanted.key in self.gaze.values():
                self.timeline.request(self.timeline.idle)
                self.timeline.shown=None
        self.rest=self.deadline=0.

    def configure(self,side,high):
        target=hd_folder(self.base) if high else None
        if side!=self.side or self.high!=target:
            self.close();self.side=side;self.high=target;self.failed.clear();self.deadline=0.

    def request(self,key,mode="once",flipped=False):
        key=self.states.get(key,key)
        self.direction=self.look_after=None
        if key in self.failed:return
        if self.timeline.request(Request(key,mode,flipped)):
            self.pending=None
            if self.rest:self.deadline=0.
            self.rest=0.
            if self.visible:self.prefetch(key)
            else:self.timeline.shown=None;self.timeline.playing=-1

    def look(self,direction,now):
        if self.preview or not self.visible:return
        if self.timeline.wanted.key not in (self.timeline.idle.key,*self.gaze.values()):return
        if direction!=self.direction:
            self.direction=direction
            self.look_after=now+.065 if direction is not None else now
        if self.look_after and now>=self.look_after:
            self.look_after=None
            key=self.gaze.get(direction,self.timeline.idle.key)
            if key not in self.failed and self.timeline.request(Request(key)):
                self.pending=None
                if self.rest:self.deadline=0.
                self.rest=0.
                self.prefetch(key)

    def prefetch(self,key):
        if key in self.decks:
            self.decks.move_to_end(key);return self.decks[key]
        if key in self.failed:return None
        shown=self.timeline.shown
        while len(self.decks)>=3:
            old=next((k for k in self.decks if not shown or k!=shown.request.key),next(iter(self.decks)))
            self.decks.pop(old).close()
        spec=self.clips[key]
        path=(self.high or self.base)/spec["file"]
        try:deck=Deck(path,self.side,spec["frames"],self.decoder)
        except (OSError,ValueError) as exc:
            self.fail(key,exc);return None
        self.decks[key]=deck
        return deck

    def fail(self,key,err):
        self.error=str(err)
        if key in self.decks:self.decks.pop(key).close()
        if self.high:
            self.close();self.high=None;self.error+=" 已恢复标准画质。"
        else:
            self.failed.add(key)
            self.timeline.request(self.timeline.idle)
            self.timeline.shown=None
            self.image=self.poster
        self.pending=None

    def prepare(self,now):
        if not self.visible or self.pending or now<max(self.deadline,self.rest):return False
        pos=self.timeline.next()
        deck=self.prefetch(pos.request.key)
        if not deck:return False
        try:
            img=deck.image(pos.frame)
        except (OSError,ValueError) as err:
            self.fail(pos.request.key,err);return False
        if img is None:return False
        if pos.request.flipped:img=img.flipped(Qt.Horizontal)
        self.pending=(pos,QPixmap.fromImage(img))
        return True

    def present(self,now):
        if not self.pending:return self.image
        pos,self.image=self.pending
        self.pending=None
        self.timeline.present(pos)
        step=1./(24*self.timeline.rate)
        self.deadline=max(now-step*.35,self.deadline)+step
        self.serial+=1
        if pos.request.key!=self.mask_key:
            self.mask=(self.base/self.clips[pos.request.key]["film"]["mask"]).read_bytes()
            self.mask_key=pos.request.key
        if not self.preview and pos.request==self.timeline.idle and pos.frame==0 and not self.timeline.leaving:
            self.rest=now+random.uniform(4.5,7.5)
            self.deadline=self.rest
        return self.image

    def hit(self,nx,ny):
        p=self.timeline.shown
        if not (0<=nx<1 and 0<=ny<1):return False
        if not p or self.mask is None:return True
        x,y=min(95,int(nx*96)),min(95,int(ny*96))
        if p.request.flipped:x=95-x
        bit=y*96+x
        return bool(self.mask[p.frame*1152+bit//8] & (128>>(bit%8)))
