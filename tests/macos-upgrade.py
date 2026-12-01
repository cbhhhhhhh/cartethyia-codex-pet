"""Install two real release archives in an isolated macOS user home and downgrade."""
import argparse
import json
import os
from pathlib import Path
import plistlib
import subprocess
import tempfile
import sys

root_dir = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root_dir / "src"))
from reminders import add, items
from dialogue import gallery

parser = argparse.ArgumentParser()
parser.add_argument("previous", type=Path)
parser.add_argument("current", type=Path)
parser.add_argument("--previous-version", default="0.2.1")
parser.add_argument("--current-version", default="0.2.2")
args = parser.parse_args()
with tempfile.TemporaryDirectory(dir="/tmp",prefix="cpp-upgrade-") as work:
    root=Path(work); home=root/"home"; home.mkdir()
    codex=home/".codex"; codex.mkdir()
    config=codex/"config.toml"; original=b"# user's Codex file\n[analytics]\nenabled = false\n"; config.write_bytes(original)
    base=home/"Library/Application Support/CodexPetPlus"; app=home/"Applications/Codex Pet Plus.app"
    env=dict(os.environ,HOME=str(home),CODEX_HOME=str(codex),CFFIXED_USER_HOME=str(home),
             PET_PLUS_HOME=str(base),CODEX_DISABLE_UPDATE_CHECK="1",PATH="/usr/bin:/bin:/usr/sbin:/sbin")
    def unpack(file,name):
        dest=root/name;dest.mkdir()
        subprocess.run(["ditto","-x","-k",file.resolve(),dest],check=True)
        return dest/"Cartethyia-Codex-Pet"
    previous = unpack(args.previous, "previous"), args.previous_version
    current = unpack(args.current, "current"), args.current_version
    def install(package,version):
        subprocess.run([package/"install.sh","--events","--no-launch"],env=env,check=True)
        assert plistlib.loads((app/"Contents/Info.plist").read_bytes())["CFBundleShortVersionString"]==version
        subprocess.run(["codesign","--verify","--deep","--strict",app],check=True)
    install(*previous)
    profile=base/"profiles/main";profile.mkdir(parents=True,exist_ok=True)
    persona=json.dumps({"persona":"Private local fixture","size":156,"shortcut":"K","pack":"upgrade-test",
                        "chatSource":"api","apiModel":"fixture-model","replyArt":False,"custom":"keep"}).encode()
    memory=json.dumps([{"user":"one","assistant":"two"}]).encode()
    pack=codex/"pets/upgrade-test"
    pack.mkdir(parents=True)
    stickers=profile/"stickers"
    stickers.mkdir()
    art=root_dir/"art/pets/cartethyia"
    manifest={"id":"upgrade-test","displayName":"Custom fixture","spriteVersionNumber":2,"spritesheetPath":"spritesheet.webp"}
    custom_files={pack/"pet.json":json.dumps(manifest).encode(),
                  pack/"spritesheet.webp":(art/"spritesheet.webp").read_bytes()}
    stored={profile/"config.json":persona,profile/"history.json":memory,profile/"memory.json":memory,
            stickers/"fixture.png":(root_dir/"src/web/portraits/happy-1.png").read_bytes(),**custom_files}
    for path,content in stored.items():
        path.write_bytes(content)
    reminder=add(base,{"text":"isolated upgrade reminder"})
    for package,version in (current, previous, current):
        install(package,version)
        for path,content in stored.items():
            assert path.read_bytes()==content, path.name
        assert "custom-fixture.png" in gallery(profile, "upgrade-test")
        assert any(r["id"]==reminder["id"] and r["text"]=="isolated upgrade reminder" for r in items(base))
    subprocess.run([base/"installer/uninstall.sh","--local-only"],env=env,check=True)
    assert config.read_bytes()==original and not app.exists() and not base.exists()
    assert all(path.read_bytes()==content for path,content in custom_files.items())
    versions = " → ".join("v" + v for _, v in (previous, current, previous, current))
    print(f"PASS  {versions}. Profile bytes preserved. Local uninstall complete.")
