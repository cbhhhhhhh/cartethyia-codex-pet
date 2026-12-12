"""Exercise both actual DMGs in a new temporary macOS home, no network or account."""

import argparse
import contextlib
import json
import os
import plistlib
import subprocess
import sqlite3
import tempfile
import time
import uuid
from pathlib import Path


def test(folder, previous, current, lily, report, upgrade_lily=None):
    home = folder / "u"
    base = folder / "d"
    codex = home / ".codex"
    profile = base / "profiles/main"
    out = home / "Applications/Codex Pet Plus.app"
    res = out / "Contents/Resources"
    old = folder / "previous"
    env = dict(
        os.environ,
        HOME=str(home),
        CFFIXED_USER_HOME=str(home),
        PET_PLUS_HOME=str(base),
        PET_PLUS_TEST_DISPOSABLE="1",
        CODEX_HOME=str(codex),
        CODEX_DISABLE_UPDATE_CHECK="1",
        ALL_PROXY="http://127.0.0.1:1",
        HTTP_PROXY="http://127.0.0.1:1",
        HTTPS_PROXY="http://127.0.0.1:1",
        NO_PROXY="localhost,127.0.0.1",
    )
    for f in (codex, profile, out.parent):
        f.mkdir(parents=True)
    config = codex / "config.toml"
    pristine = b"# lifecycle fixture\n[features]\nplugins = true\n"
    config.write_bytes(pristine)
    custom = codex / "pets/private-pet/pet.json"
    custom.parent.mkdir(parents=True)
    custom.write_bytes(b"{}")
    marker = folder / "my-dmg.dmg"
    marker.write_bytes(b"other document")
    results = {}

    def check(name, predicate):
        if not predicate:
            raise AssertionError(name)
        results[name] = True
        print(name, flush=True)

    def call(*args):
        p = subprocess.run(args, env=env, capture_output=True, timeout=120)
        if p.returncode:
            raise RuntimeError(Path(args[0]).name, p.returncode, p.stderr.decode()[-240:])
        return p.stdout

    def manage(*args):
        return json.loads(call(res / "pet-python", "-B", res / "maintenance.py", *args))

    def image(path, version):
        mount = folder / "mounted"
        mount.mkdir(exist_ok=True)
        call("/usr/bin/hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mount, path)
        try:
            assert not out.exists()
            call("/usr/bin/ditto", mount / "Codex Pet Plus.app", out)
            call("/usr/bin/codesign", "--verify", "--deep", "--strict", out)
            check(
                "DMG " + version,
                os.readlink(mount / "Applications") == "/Applications"
                and plistlib.loads((out / "Contents/Info.plist").read_bytes())[
                    "CFBundleShortVersionString"
                ]
                == version,
            )
        finally:
            call("/usr/bin/hdiutil", "detach", mount)

    def wait(cond):
        deadline = time.monotonic() + 50
        while time.monotonic() < deadline:
            if cond():
                return True
            time.sleep(0.15)
        return False

    @contextlib.contextmanager
    def run():
        (profile / "status.json").unlink(missing_ok=True)
        proc = subprocess.Popen(
            [out / "Contents/MacOS/Companion", "--background", "--profile", "main"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
        )
        try:
            assert wait(
                lambda: (
                    proc.poll() is None
                    and (profile / "status.json").exists()
                    and (base / "events.sock").is_socket()
                )
            )
            yield proc
        finally:
            proc.terminate()
            proc.wait(timeout=8)
            time.sleep(0.7)

    v7 = upgrade_lily is not None
    image(previous, "0.4.3" if v7 else "0.4.2")
    call(res / "configure-app.sh")
    (base / "onboarding-v3.json").write_text("{}")
    if v7:
        manage("import", lily)
    else:
        call(res / "pet-python", "-B", res / "characters.py", "import", lily)
    slot = base / "characters/lily"
    if not v7:
        (slot / "use-classic").touch()
    cfg = dict(
        pack="lily",
        rounds=8,
        characterSchema=1,
        persona="synthetic",
        placement="off",
        randomActions=False,
        chat=False,
        whispers=False,
        notifications=False,
        fullResolution=True,
    )
    (profile / "config.json").write_text(json.dumps(cfg))
    f = profile / "characters/lily/history.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps([dict(id=str(uuid.uuid4()), user="fixture", assistant="test")]))

    def selected():
        return json.loads((profile / "config.json").read_bytes())

    with run() as p:
        check(
            "old GUI and broker with selected optional role",
            p.poll() is None
            and selected()["pack"] == "lily"
            and (slot / "use-classic").exists() != v7,
        )
    if v7:
        # The old app creates this table lazily. Use the old, shipped writer.
        call(
            res / "pet-python", "-B", "-c",
            "import sys, pathlib; sys.path.insert(0, sys.argv[1]); import reminders; "
            "reminders.add(pathlib.Path(sys.argv[2]), {'text':'fixture todo'})",
            res, base,
        )
        # Short context references the actual persistent history IDs.
        short_memory = json.loads(f.read_bytes())
        check("old memory is nonempty", len(short_memory) == 1 and bool(short_memory[0]["id"]))
        (profile / "characters/lily/memory.json").write_text(json.dumps(short_memory))
    original = json.loads(f.read_bytes())
    call("cp", "-cR", base / "characters", folder / "packs")
    out.rename(old)
    image(current, "0.7.0" if v7 else "0.4.3")

    def upgrade(label):
        if v7:
            with run() as p:
                check(
                    label + " old pack still selected offline",
                    selected()["pack"] == "lily" and selected()["rounds"] == 8,
                )
                check(
                    label + " no implicit upgrade",
                    json.loads((slot / "current.json").read_bytes())["version"] == "2.1.0",
                )
                check(
                    label + " persona and history retained",
                    selected()["persona"] == "synthetic" and json.loads(f.read_bytes()) == original,
                )
                check(
                    label + " short memory retained",
                    json.loads((profile / "characters/lily/memory.json").read_bytes()) == short_memory,
                )
                check(
                    label + " update offered",
                    next(x for x in manage("inventory")["roles"] if x["id"] == "lily")["upgrade"],
                )
            manage("import", upgrade_lily)
            check(
                label + " app and role versions separate",
                json.loads((slot / "current.json").read_bytes())["version"] == "2.2.0",
            )
            with run() as p:
                check(
                    label + " new pack retains preferences",
                    selected()["pack"] == "lily"
                    and selected()["persona"] == "synthetic"
                    and selected()["rounds"] == 8,
                )
                with sqlite3.connect(base / "reminders.sqlite3") as db:
                    check(
                        label + " todo preserved",
                        db.execute(
                            "SELECT count(*) FROM reminder WHERE body='fixture todo'"
                        ).fetchone()[0]
                        == 1,
                    )
            return
        with run() as p:
            check(
                label + " migrated",
                wait(
                    lambda: (
                        (slot / "versions/2.1.0/character.json").exists()
                        and json.loads((slot / "current.json").read_text())["version"] == "2.1.0"
                        and not (slot / "use-classic").exists()
                    )
                ),
            )
            check(
                label + " keeps current role",
                selected()["pack"] == "lily" and selected()["persona"] == "synthetic",
            )
            check(
                label + " no classic",
                not (slot / "use-classic").exists()
                and not (slot / "versions/2.1.0/classic").exists(),
            )
            check(label + " preserves active HD", (slot / "parts/2.1.0/hd/part.json").exists())
            check(label + " archives unchanged", json.loads(f.read_bytes()) == original)
            check(label + " local broker alive", p.poll() is None)
            check(
                label + " no unsolicited packs",
                sorted(r["id"] for r in manage("inventory")["roles"] if r["current"])
                == ["cartethyia", "lily"],
            )

        # When another bundle with the same ID is running (e.g. the real daily pet),
        # the GUI deliberately defers cleanup. Only this private home has been stopped.
        if (slot / "versions/2.0.0").exists():
            check(label + " deferred cleanup", manage("cleanup")["retired"] == ["lily"])
        check(label + " old version retired", not (slot / "versions/2.0.0").exists())

    upgrade("upgrade")
    for kind in ("hd", "web"):
        if v7:
            manage("import", upgrade_lily.parent / ("cartethyia-2.3.0-" + kind + ".petpart"))
            folder_part = base / "characters/cartethyia/parts/2.3.0" / kind
            check("validated " + kind, (folder_part / "part.json").is_file())
            manage("remove", "cartethyia", kind)
            check("removes " + kind, not folder_part.exists())
            continue
        manage("reuse", "cartethyia", kind, old / "Contents/Resources/pets/cartethyia")
        check(
            "reuses bundled " + kind,
            (base / "characters/cartethyia/parts/2.2.0" / kind / "part.json").exists(),
        )
        manage("remove", "cartethyia", kind)
        check("removes " + kind, not (base / "characters/cartethyia/parts/2.2.0" / kind).exists())
    with run() as p:
        check("idempotent launch", p.poll() is None and json.loads(f.read_bytes()) == original)
    out.rename(folder / "modern")
    old.rename(out)
    (base / "characters").rename(folder / "latest-packs")
    (folder / "packs").rename(base / "characters")
    with run() as p:
        check(
            "rollback app and packs",
            p.poll() is None
            and selected()["pack"] == "lily"
            and json.loads(f.read_bytes()) == original,
        )
    out.rename(old)
    (folder / "modern").rename(out)
    upgrade("re-upgrade")
    manage("remove", "lily", "standard")
    check("removed role keeps personal history", json.loads(f.read_bytes()) == original)
    with run() as p:
        check(
            "missing role remembered",
            selected().get("pendingPackRestore") == "lily" and selected()["pack"] == "cartethyia",
        )
    assert (
        out.is_relative_to(home)
        and (base / "active-app").resolve() == out.resolve()
        and out.parent.parent == home
    )
    call("/bin/bash", base / "installer/uninstall.sh", "--local-only")
    check(
        "uninstall removes app, runtime and plugin",
        not out.exists()
        and not base.exists()
        and not (codex / "plugins/cache/cartethyia-local").exists(),
    )
    check(
        "original Codex configuration and unrelated data remain",
        config.read_bytes() == pristine
        and custom.read_bytes() == b"{}"
        and marker.read_bytes() == b"other document",
    )
    if v7:
        image(current, "0.7.0")
        call(res / "configure-app.sh")
        (base / "onboarding-v3.json").write_text("{}")
        profile.mkdir(parents=True, exist_ok=True)
        (profile / "config.json").write_text(json.dumps(dict(cfg, pack="cartethyia")))
        with run() as p:
            check("fresh install", p.poll() is None and selected()["pack"] == "cartethyia")
            entries = [r for r in manage("inventory")["roles"] if r["current"]]
            check(
                "ships standard Cartethyia only",
                len(entries) == 1
                and entries[0]["current"] == "2.3.0"
                and not entries[0]["parts"]["hd"]["installed"]
                and not entries[0]["parts"]["web"]["installed"],
            )
        call("/bin/bash", base / "installer/uninstall.sh", "--local-only")
        check(
            "clean uninstall from fresh installation",
            not out.exists()
            and not base.exists()
            and config.read_bytes() == pristine
            and custom.read_bytes() == b"{}",
        )
    report.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--upgrade-lily", type=Path)
    for name in ["previous", "current", "lily", "report"]:
        parser.add_argument(name, type=Path)
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="cpp-lifecycle-") as td:
        test(Path(td), **vars(parser.parse_args()))
