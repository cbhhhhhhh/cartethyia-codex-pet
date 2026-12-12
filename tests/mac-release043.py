"""Exercise both actual DMGs in a new temporary macOS home, no network or account."""

import argparse
import contextlib
import json
import os
import plistlib
import subprocess
import tempfile
import time
import uuid
from pathlib import Path


def test(folder, previous, current, lily, report):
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

    image(previous, "0.4.2")
    call(res / "configure-app.sh")
    (base / "onboarding-v3.json").write_text("{}")
    call(res / "pet-python", "-B", res / "characters.py", "import", lily)
    slot = base / "characters/lily"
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
            "old GUI, broker and classic selection",
            p.poll() is None and selected()["pack"] == "lily" and (slot / "use-classic").exists(),
        )
    original = json.loads(f.read_bytes())
    call("cp", "-cR", base / "characters", folder / "packs")
    out.rename(old)
    image(current, "0.4.3")

    def upgrade(label):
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
                not (slot / "use-classic").exists() and not (slot / "versions/2.1.0/classic").exists(),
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
    report.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ["previous", "current", "lily", "report"]:
        parser.add_argument(name, type=Path)
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="cpp-lifecycle-") as td:
        test(Path(td), **vars(parser.parse_args()))
