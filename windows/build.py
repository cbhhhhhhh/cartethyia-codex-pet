"""Build from a clean Windows x64 checkout. Only verified upstream files enter the payload."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
CACHE=Path(tempfile.gettempdir())/"Cartethyia-build"
BUILD=ROOT/".build"
STAGE=BUILD/"windows-app-0.4.2"
# Package only the manifest of this build; a removed source must never survive in staging.
if STAGE.is_dir():
    assert STAGE.resolve().parent == BUILD.resolve() and not STAGE.is_symlink()
    shutil.rmtree(STAGE)
RUNTIME=STAGE/"runtime"
CACHE.mkdir(exist_ok=True)
BUILD.mkdir(exist_ok=True)
STAGE.mkdir(exist_ok=True)
RUNTIME.mkdir(exist_ok=True)



def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def checked(filename,url,digest):
    local=Path(os.environ.get("PET_PLUS_BUILD_CACHE",str(CACHE)))/filename
    if local.is_file() and sha(local)==digest:return local
    path=CACHE/filename
    if not path.exists() or sha(path)!=digest:
        tmp=path.with_suffix(".part")
        subprocess.run(["curl.exe","-fLsS","--retry","2","-o",str(tmp),url],check=True)
        if sha(tmp)!=digest:
            raise RuntimeError("SHA-256 mismatch: "+filename)
        os.replace(tmp,path)
    return path


def copy(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,dest)


def extract(archive,select,target):
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            if entry.is_dir() or not select(entry.filename):
                continue
            path=(target/entry.filename).resolve()
            if not path.is_relative_to(target.resolve()):
                raise ValueError("Invalid archive member")
            path.parent.mkdir(parents=True,exist_ok=True)
            with z.open(entry) as inp,path.open("wb") as out:
                shutil.copyfileobj(inp,out)


def wheel(package,digest,predicate):
    import urllib.request
    with urllib.request.urlopen(f"https://pypi.org/pypi/{package}/6.9.3/json",timeout=30) as response:
        info=json.load(response)
    item=next(x for x in info["urls"] if x["filename"].endswith("win_amd64.whl"))
    path=checked(item["filename"],item["url"],digest)
    extract(path,predicate,RUNTIME)


def qt_member(n):
    if ".dist-info/" in n:
        return "/licenses/" in n or n.endswith("METADATA")
    if not n.startswith("PySide6/"):
        return False
    p=Path(n)
    if p.suffix==".py" or n.startswith("PySide6/support/"):
        return True
    if p.parent.name=="PySide6":
        if p.suffix==".pyd":
            return p.stem in {"QtCore","QtGui","QtWidgets","QtNetwork","QtQml"}
        return p.suffix==".dll" and (not p.stem.startswith("Qt6") or p.stem in {"Qt6Core","Qt6Gui","Qt6Widgets","Qt6Network","Qt6Qml","Qt6QmlMeta","Qt6QmlModels","Qt6QmlWorkerScript"})
    return p.name in {"qwindows.dll","qwebp.dll","qico.dll","qjpeg.dll","qmodernwindowsstyle.dll"}


py=checked("python.zip","https://www.python.org/ftp/python/3.13.9/python-3.13.9-embed-amd64.zip",
           "91d828c2da3a029b41699e918674a0cb379c02cf20dab9c501306885f837402a")
extract(py,lambda n:True,RUNTIME)
(RUNTIME/"python313._pth").write_text("python313.zip\n.\n../windows\n../src\n",encoding="ascii")
wheel("PySide6-Essentials","21f98077c135864473089e59a6a0bd828e64c6644b3dd7267b102da4a2ee8f21",qt_member)
wheel("shiboken6","f1498176d2d5bcade7d662e1fc5143980fb008b6c78b966289d29a4ae86cd0c6",
      lambda n:n.endswith((".py",".dll",".pyd","METADATA",".txt")))
sys.path.insert(0, str(ROOT/"src"))
import characters
index = json.loads((ROOT/"characters/index-042.json").read_text(encoding="utf8"))
for entry in index["characters"]:
    if entry["id"]!="cartethyia":continue
    archive = checked(f"{entry['id']}-{entry['version']}.petpack",entry["url"],entry["sha256"])
    target = STAGE/"src/pets"/entry["id"]
    extract(archive,lambda name: bool(characters.safe_name(name)),target)
    manifest = characters.read(target/characters.SUMS)
    payload = {p.relative_to(target).as_posix():sha(p) for p in target.rglob("*")
               if p.is_file() and p.name!=characters.SUMS}
    if payload!=manifest or characters.validate(target)["version"]!=entry["version"]:
        raise ValueError("Role payload differs: "+entry["id"])
for f in ("index-042.json","windows-film-042.json"):
    copy(ROOT/"characters"/f,STAGE/"characters"/f)
# Match the released Mac app. The historical roles.json omits Lily, who
# used to ship with both installers. Keep the old catalog intact for 0.3.0.
film_catalog = ROOT/"characters/film/editions/catalog.json"
cards = json.loads(film_catalog.read_bytes())
if {card["id"] for card in cards} != {entry["id"] for entry in index["characters"] if entry["id"]!="cartethyia"}:
    raise ValueError("The movie catalog must describe every optional companion")
for card in cards:
    cover = ROOT/"characters/catalog"/card["cover"]
    if cover.name != card["cover"] or not card.get("nameEN") or not card.get("description"):
        raise ValueError("Missing movie catalog preview for "+card["id"])
    copy(cover,STAGE/"characters/catalog"/cover.name)
copy(film_catalog,STAGE/"characters/catalog/roles.json")
for f in (ROOT/"src/web").iterdir():
    if f.is_file():copy(f,STAGE/"src/web"/f.name)
font=checked("LXGWWenKai-Regular.ttf",
    "https://github.com/lxgw/LxgwWenKai/releases/download/v1.530/LXGWWenKai-Regular.ttf",
    "2d73eea94ad808999d90c0000c239a84a33b09d4bc6ab6c5b8bbf1eda8a7fc8b")
copy(font,STAGE/"art/fonts"/font.name)
copy(ROOT/"src/api-prices.json", STAGE/"src/api-prices.json")
lexicon = checked("jieba-0.42.1.tar.gz",
                  "https://files.pythonhosted.org/packages/c6/cb/18eeb235f833b726522d7ebed54f2278ce28ba9438e3135ab0278d9792a2/jieba-0.42.1.tar.gz",
                  "055ca12f62674fafed09427f176506079bc135638a14e23e25be909131928db2")
with tarfile.open(lexicon, "r:gz") as archive:
    words = set()
    for line in archive.extractfile("jieba-0.42.1/jieba/dict.txt"):
        word, _, tag = line.decode("utf8").split()
        if tag == "ns" and len(word) >= 2:
            words.add(word)
(STAGE/"src").mkdir(exist_ok=True)
(STAGE/"src/place-names-zh.txt").write_text("\n".join(sorted(words)), encoding="utf8")
for filename in ("local_api","film_pack","pricing","characters","reply_schema","state","observe","watch","archive","reminders","weather","mcp","dialogue","pet_response","providers","preference","usage","win_credentials"):
    copy(ROOT/f"src/{filename}.py", STAGE/f"src/{filename}.py")
for filename in ("film","film_timeline","film_assets","rig","webstage","movie_library","app","placement","cards","common","core","events","event_broker","broker_client","library","roles","settings","speech","legacy","pet","service","transport"):
    copy(ROOT/f"windows/{filename}.py", STAGE/f"windows/{filename}.py")
for f in ("LICENSE","NOTICE","windows/THIRD-PARTY.txt","examples/config.json","art/cartethyia.ico","docs/WINDOWS.md"):
    copy(ROOT/f,STAGE/f)
for f in ("LGPL-3.0-only.txt","GPL-3.0-only.txt","jieba-MIT.txt","LXGW-WenKai-OFL.txt"):
    copy(ROOT/"windows/licenses"/f,STAGE/"windows/licenses"/f)
commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
modified=subprocess.check_output(["git","status","--porcelain","--untracked-files=no","--","src","windows","scripts","art","examples","docs/WINDOWS.md"],cwd=ROOT,text=True)
(STAGE/"windows-build.json").write_text(json.dumps(dict(version="0.4.2",commit=commit,modified=bool(modified.strip()))),encoding="utf8")
csc=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
subprocess.run([str(csc),"/nologo","/unsafe","/optimize","/platform:x64","/out:"+str(STAGE/"FilmDecode.exe"),str(ROOT/"windows/FilmDecode.cs")],check=True)
subprocess.run([str(csc),"/nologo","/target:winexe","/platform:x64","/r:System.Windows.Forms.dll",
                "/win32icon:"+str(STAGE/"art/cartethyia.ico"),"/out:"+str(STAGE/"Cartethyia.exe"),str(ROOT/"windows/Launcher.cs")],check=True)
iscc=shutil.which("ISCC") or str(Path(os.environ["LOCALAPPDATA"])/"Programs/Inno Setup 6/ISCC.exe")
entries=[]
for file in sorted(RUNTIME.rglob("*")):
    if not file.is_file() or "__pycache__" in file.parts or file.suffix==".pyc":
        continue
    rel=file.relative_to(STAGE)
    entries.append(f'Source: "..\\.build\\windows-app-0.4.2\\{rel}"; DestDir: "{{app}}\\{rel.parent}"; '
                   f'Flags: ignoreversion; Check: NeedsRuntimeFile(\'{rel}\', \'{sha(file)}\')')
retired=[]
for role,files in json.loads((ROOT/"windows/bundled-030-sha256.json").read_text()).items():
    for name,digest in files.items():
        rel=Path("src/pets")/role/characters.safe_name(name)
        if not (STAGE/rel).exists():
            retired.append(f'Type: files; Name: "{{app}}\\{rel}"; Check: OldBundledFile(\'{rel}\', \'{digest}\')')
(BUILD/"retired-files.iss").write_text("\n".join(retired),encoding="utf-8-sig")
(BUILD/"runtime-files.iss").write_text("\n".join(entries),encoding="utf-8-sig")
subprocess.run([iscc,"/Qp",str(ROOT/"windows/setup.iss")],check=True)
out=ROOT/"dist/Codex-Pet-Plus-0.4.2-Windows-x64-Setup.exe"
out.with_name(out.name+".sha256").write_text(sha(out)+"  "+out.name+"\n",encoding="ascii")
print(out)

