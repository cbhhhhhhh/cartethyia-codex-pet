"""Exercise library import, the public index and a controlled update of exactly one synthetic role."""
import io
import json
import os
import errno
from pathlib import Path
import shutil
import sys
import tempfile
import time
from unittest.mock import patch
import subprocess
import zipfile

install, output = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path[:0]=[str(install/"windows"),str(install/"src")]
with tempfile.TemporaryDirectory(prefix="petpack-win-") as workspace:
    area=Path(workspace)
    os.environ.update(LOCALAPPDATA=workspace,CODEX_HOME=str(area/"codex"))
    import characters as chars
    from PySide6.QtCore import Qt
    from app import QApplication, Companion, QLocalServer
    qt=QApplication([]);qt.setQuitOnLastWindowClosed(False)
    owner=Companion("imports",QLocalServer())
    owner.open_library();lib=owner.library
    def wait():
        deadline=time.monotonic()+90
        while lib.busy and time.monotonic()<deadline:
            qt.processEvents();time.sleep(.01)
        assert not lib.busy
    try:
        source=area/"source"
        legacy=Path(sys.argv[3]).resolve() if len(sys.argv)>3 else chars.bundled()/"lily"
        shutil.copytree(legacy,source)
        meta=chars.metadata(source);meta.update(id="paper-test",version="1.0.0",name="纸船",actionAliases={})
        chars.put(source/"character.json",meta)
        pet=chars.read(source/"pet.json");pet["id"]="paper-test";chars.put(source/"pet.json",pet)
        first=chars.read(source/"repertoire.json")[:1];title=first[0]["title"]
        clip=chars.read(source/"pet-plus.json")["clips"][title]
        for f in (source/"clips").iterdir():
            if f.name!=Path(clip["file"]).name:f.unlink()
        chars.put(source/"repertoire.json",first);chars.put(source/"pet-plus.json",{"clips":{title:clip}})
        chars.put(source/"behavior.json",{"cues":{},"work":{}})
        arc=area/"paper.petpack";chars.export(source,arc)
        # Both writers publish through the same Windows byte-range lock.
        commands=[[str(install/"runtime/python.exe"),"-X","utf8","-B",str(install/"src/characters.py"),"import",str(arc)]]*2
        jobs=[subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) for cmd in commands]
        results=[job.communicate(timeout=60) for job in jobs]
        for job,(_,stderr) in zip(jobs,results):
            assert job.returncode==0,stderr.decode("utf8","replace")
        lib.job("import",str(arc));wait()
        assert any(x in lib.feedback.text() for x in ("已导入","已核验")) and lib.selection()=="paper-test" and owner.config["pack"]=="cartethyia"
        lib.activate();owner.setting("persona","折纸合成人设")
        chars.put(owner.role_folder/"memory.json",[{"user":"seed"}])
        def locate(key):
            lib.list.setCurrentRow(next(i for i in range(lib.list.count()) if lib.list.item(i).data(Qt.UserRole)==key))
        installed_public={k:chars.metadata(chars.root(k))["version"] for k in ("lily","cartethyia") if (chars.root(k)/"character.json").is_file()}
        for public in installed_public:
            locate(public);lib.update_btn.click();wait()
            assert "已是最新" in lib.feedback.text() and owner.config["pack"]=="paper-test"
        locate("paper-test")
        meta.update(version="1.0.1",description="折纸新动作");chars.put(source/"character.json",meta)
        newer=area/"newer.petpack";chars.export(source,newer)
        url=f"https://github.com/{chars.REPO}/releases/download/pack-paper-test-v1.0.1/paper-test-1.0.1.petpack"
        entry=dict(id="paper-test",version="1.0.1",sha256=chars.digest(newer),url=url)
        with patch("characters.remote_index",return_value=[entry]),patch("characters.urlopen",side_effect=lambda *_a,**_k:io.BytesIO(newer.read_bytes())) as download:
            lib.update_btn.click();wait()
            assert lib.new_version=="1.0.1" and download.call_count==0
            before=chars.metadata(chars.root("paper-test"))["version"]
            # Interrupt after the first downloaded chunk. The UI reports the
            # cancellation and the selected installation stays usable.
            class CancelReader(io.BytesIO):
                def read(self,n=-1):
                    data=super().read(n)
                    if data:lib.cancel.set()
                    return data
            with patch("characters.urlopen",side_effect=lambda *_a,**_k:CancelReader(newer.read_bytes())):
                lib.job("update","paper-test");wait()
            assert "取消" in lib.feedback.text() and chars.metadata(chars.root("paper-test"))["version"]==before
            # Inject ENOSPC during extraction into the staging directory.
            with patch("characters.shutil.copyfileobj",side_effect=OSError(errno.ENOSPC,"QA disk full")):
                lib.job("import",str(newer));wait()
            assert "disk full" in lib.feedback.text() and chars.metadata(chars.root("paper-test"))["version"]==before
            lib.job("update","paper-test");wait()
            assert download.call_count==1 and chars.metadata(chars.root("paper-test"))["version"]=="1.0.1"
        assert owner.config["persona"]=="折纸合成人设" and chars.read(owner.role_folder/"memory.json")==[{"user":"seed"}]
        assert all(chars.metadata(chars.root(k))["version"]==v for k,v in installed_public.items())
        lib.job("import",str(arc));wait();assert "较新版本" in lib.feedback.text()
        meta["description"]="同版本不同内容";chars.put(source/"character.json",meta)
        changed=area/"conflict.petpack";chars.export(source,changed)
        lib.job("import",str(changed));wait();assert "同版本" in lib.feedback.text()
        with zipfile.ZipFile(changed,"a") as stream:stream.writestr("extra.json","{}")
        lib.job("import",str(changed));wait();assert "校验失败" in lib.feedback.text()
        assert chars.metadata(chars.root("paper-test"))["description"]=="折纸新动作"
        result=dict(concurrent_import_processes=2,duplicate_import=True,public_roles_checked=len(installed_public),cancelPreservedOldVersion=True,simulatedDiskFullPreservedOldVersion=True,preview_kept_active_role=True,
            explicit_update_checks_downloads=0,explicit_update_downloads=1,test_update_provider="in-memory public-index fixture",
            active_role_after_update="paper-test",memory_and_persona_retained=True,
            bundled_roles_unmodified=True,downgrade_conflict_tamper_rejected=True)
        output.write_text(json.dumps(result,indent=2),encoding="utf8")
        print(json.dumps(result))
    finally:
        owner.shutdown()
        for window in qt.topLevelWidgets():window.hide()
