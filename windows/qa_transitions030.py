"""Exercise the installed event service with a signed-in synthetic profile and empty project."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from qa_account import account_home

install=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
repo=Path(__file__).resolve().parent
with account_home() as (home,empty), tempfile.TemporaryDirectory(prefix="pet-hooks-local-") as local:
    config=home/"config.toml"
    config.write_text(config.read_text().replace("plugins=false","plugins=true"),encoding="utf8")
    env=dict(os.environ,LOCALAPPDATA=local,CARTETHYIA_QA_INSTALL=str(install),CARTETHYIA_TURN_QA=str(out))
    exe=install/"runtime/python.exe"
    subprocess.run([exe,"-B",install/"windows/service.py","register"],env=env,cwd=empty,check=True)
    try:
        subprocess.run([exe,"-X","utf8","-B",repo/"qa_transition.py"],env=env,cwd=empty,check=True,timeout=600)
    finally:
        subprocess.run([exe,"-B",install/"windows/service.py","unregister"],env=env,cwd=empty,check=True)
