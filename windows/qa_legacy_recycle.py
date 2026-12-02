"""Verify that only an isolated, synthetic legacy asset is recycled and can be restored."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

install, output=Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()
if len(sys.argv)>3:
    sys.path[:0]=[str(install/"windows"),str(install/"src")]
    from PySide6.QtWidgets import QApplication,QMessageBox
    from unittest.mock import patch
    from app import Companion,QLocalServer
    from common import DATA
    qt=QApplication([]);qt.setQuitOnLastWindowClosed(False)
    o=Companion("recycle",QLocalServer());o.open_settings(3);w=o.settings
    try:
        assert len(w.legacy_paths)==1 and w.clean.isVisible()
        with patch.object(QMessageBox,"question",return_value=QMessageBox.No):w.clean_models()
        assert w.legacy_paths[0].is_file()
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):w.clean_models()
        assert not w.legacy_paths and not w.clean.isVisible()
        assert (DATA/"runtime/user-custom.gguf").is_file()
    finally:o.shutdown()
    sys.exit()
from win32com.client import Dispatch
with tempfile.TemporaryDirectory(prefix="pet-recycle-synthetic-") as local:
    folder=Path(local)/"CartethyiaPet/runtime"
    folder.mkdir(parents=True)
    fake=folder/"qwen2.5-1.5b-instruct-q4_k_m.gguf"
    fake.write_bytes(b"synthetic model cleanup verification")
    unrelated=folder/"user-custom.gguf";unrelated.write_bytes(b"preserve me")
    env=dict(os.environ,LOCALAPPDATA=local,CODEX_HOME=str(Path(local)/"codex"))
    subprocess.run([install/"runtime/python.exe","-X","utf8","-B",Path(__file__),install,output,"--fixture"],check=True,env=env,timeout=35)
    assert not fake.exists() and unrelated.read_bytes()==b"preserve me"
    bin_folder=Dispatch("Shell.Application").NameSpace(10)
    for item in bin_folder.Items():
        if (str(item.ExtendedProperty("System.Recycle.DeletedFrom")).casefold()==str(folder).casefold()
                and item.Name in (fake.name,fake.stem)):
            item.InvokeVerb("undelete")
            break
    for _ in range(70):
        if fake.exists():break
        time.sleep(.1)
    assert fake.read_bytes()==b"synthetic model cleanup verification"
    evidence=dict(confirmation_cancel_preserved=True,confirmed_recycle=True,restored_exact_fixture=True,unrelated_gguf_retained=True)
    output.write_text(json.dumps(evidence,indent=2),encoding="utf8")
    print(json.dumps(evidence))
