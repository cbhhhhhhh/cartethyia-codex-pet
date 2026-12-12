"""Check split resources, repair, web range access and failure-safe role removal in a disposable home."""

import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / ".build/Codex Pet Plus.app/Contents/Resources"
release=os.getenv("CPP_TEST_RELEASE","043")
PACKS = ROOT / ("dist/"+release+"-packs")
sys.path.insert(0, str(RES))
report = {}


def check(label, value):
    assert value, label
    report[label] = True


def reject(label, func):
    try:
        func()
    except (ValueError, OSError, zipfile.BadZipFile):
        check(label, True)
    else:
        raise AssertionError(label)


with tempfile.TemporaryDirectory(prefix="cpp-test-", dir="/tmp") as tmp:
    home = Path(tmp)
    os.environ.update(
        CODEX_HOME=str(home / "codex"), PET_PLUS_HOME=str(home / "pet"), PET_PLUS_TEST_DISPOSABLE="1"
    )
    import characters as c
    import distribution as d
    import maintenance as m
    import packparts as pp
    from local_api import LocalStage

    main = m.HOME / "profiles/main"
    c.put(main / "config.json", {"pack": "cartethyia"})
    inventory = m.main("inventory")
    check(
        "fresh install with no add-ons",
        [r["id"] for r in inventory["roles"] if r["current"]] == ["cartethyia"],
    )
    profile = "cartethyia"
    stage = LocalStage(main, lambda e: None, lambda: {"pack": profile})

    def get(auth=True):
        r = c.root(profile)
        name = c.read(r / "pet-plus.json")["states"]["idle"]
        headers = {"Authorization": "Bearer " + stage.token, "Range": "bytes=0-1023"} if auth else {}
        try:
            with urlopen(
                Request(stage.origin + "/v1/film/" + quote(name), headers=headers), timeout=5
            ) as response:
                data = response.read()
                return response.status, len(data), data[4:8] == b"ftyp"
        except HTTPError as err:
            err.close()
            return err.code

    try:
        check("no token sees no film", get(False) == 403)
        check("web video missing before opt-in", get() == 404)
        web = PACKS / d.packages(m.record("cartethyia"),"web")["file"]
        m.main("import", str(web))
        check("authenticated ranged web playback", get() == (206, 1024, True))
        m.main("remove", "cartethyia", "web")
        check(
            "web removal leaves standard intact",
            get() == 404 and m.check_player(c.root(profile)) is None,
        )
    finally:
        stage.close()
    reject("builtin standard cannot be removed", lambda: m.main("remove", "cartethyia", "standard"))
    role = "phrolova"
    standard = PACKS / d.packages(m.record(role),"standard")["file"]
    r = m.record(role)
    reject(
        "optional file before its dependency",
        lambda: m.main("import", str(PACKS / d.packages(r,"web")["file"])),
    )
    reject(
        "other role in an official download",
        lambda: m.install_file(standard, m.record("phoebe"), "standard"),
    )
    # Replay a download whose body was completely cached when the process stopped.
    part = d.file_for(d.packages(r, "standard"))
    part.parent.mkdir(exist_ok=True)
    shutil.copyfile(standard, part)
    m.main("download", role, "standard", "normal")
    check(
        "resume completed body and remove cache",
        not part.exists() and c.metadata(c.root(role))["version"] == r["version"],
    )
    original = c.root(role)
    check("same version is idempotent", m.main("import", str(standard)) == {"id": role})
    with tempfile.TemporaryDirectory(dir=home) as work:
        work = Path(work)
        pp.extract(standard, work)
        meta = c.metadata(work)
        c.put(work / c.META, dict(meta, persona="conflicting content"))
        c.put(work / c.SUMS, pp.files(work))
        reject("same version with different content", lambda: m.install_base(work))
        c.put(work / c.META, dict(meta, distribution="windows-standard"))
        c.put(work / c.SUMS, pp.files(work))
        reject("wrong platform", lambda: m.install_base(work))
    check("rejected content cannot switch current", c.root(role) == original)
    f = next((original / "films").glob("*-small.mov"))
    f.write_bytes(b"broken")
    check("damage detected", m.diagnose(role)["rows"]["角色资源"] == "需要修复")
    m.install_file(standard, r, "standard", True)
    check("restored from verified archive", m.diagnose(role)["rows"]["角色资源"].startswith("完整"))
    portrait = next((original / "portraits").glob("*.png"))
    blob = portrait.read_bytes()
    for name in ("main", "other"):
        folder = m.HOME / "profiles" / name
        if name != "main":
            c.put(folder / "config.json", {"pack": "cartethyia"})
        c.put(
            folder / "characters" / role / "history.json",
            [dict(user="fixture", assistant="fixture", art=[str(portrait)])],
        )
    m.main("remove", role, "standard")
    for name in ("main", "other"):
        row = c.read(m.HOME / "profiles" / name / "characters" / role / "history.json")[0]
        check("portable illustration " + name, Path(row["art"][0]).read_bytes() == blob)
    check("removal preserves profiles", not original.exists() and (main / "config.json").exists())
    if release=="070":
        slot=m.LIB/"lily"
        folder=slot/"versions/2.1.0"
        old=ROOT/".build/070/parts/lily-2.1.0-mac.petpack"
        pp.extract(old,folder)
        c.put(slot/"current.json",dict(version="2.1.0"))
        next((folder/"films").glob("*-small.mov")).write_bytes(b"bad")
        m.main("migrate")
        m.main("cleanup")
        check("damaged earlier standard retained",c.latest_root("lily")==folder and folder.exists()
              and not (slot/"versions/2.2.0").exists())
        check("old version offers upgrade",next(r for r in m.inventory()["roles"] if r["id"]=="lily")["upgrade"])
    else:
        old = ROOT / ".build/043/source/lily.petpack"
        slot = m.LIB / "lily"
        folder = slot / "versions/2.0.0"
        pp.extract(old, folder)
        c.put(slot / "current.json", dict(version="2.0.0"))
        (slot / "use-classic").touch()
        next((folder / "films").glob("*-small.mov")).write_bytes(b"bad")
        result = m.main("migrate")
        check(
            "damaged older role retained",
            len(result["issues"]) == 1
            and folder.exists()
            and c.latest_root("lily") == folder
            and not (slot / "versions/2.1.0").exists(),
        )
        m.main("cleanup")
        check("no premature cleanup", folder.exists())
out = ROOT / ".build"/release/"tracks.json"
out.write_text(json.dumps(report, indent=2) + "\n")
print(len(report), "passed")
