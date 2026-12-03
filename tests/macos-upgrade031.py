"""Exercise an earlier public app and a new DMG in an isolated macOS profile."""

import argparse
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import time


def run(*args, env=None):
    return subprocess.run(
        [str(a) for a in args], env=env, capture_output=True, check=True
    )


def check(flag, key):
    if not flag:
        raise AssertionError(key)
    evidence[key] = True


def version(app):
    return plistlib.loads((app / "Contents/Info.plist").read_bytes())[
        "CFBundleShortVersionString"
    ]


def copy(source, target):
    if target.exists():
        shutil.rmtree(target)
    run("ditto", source, target)


def launch(app, env):
    proc = subprocess.Popen(
        [str(app / "Contents/MacOS/Companion"), "--background"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            children = subprocess.run(
                ["pgrep", "-P", str(proc.pid)], capture_output=True, text=True
            )
            if (
                proc.poll() is None
                and children.stdout.strip()
                and (Path(env["PET_PLUS_HOME"]) / "events.sock").exists()
            ):
                return True
            time.sleep(0.1)
        return False
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=12)


def put(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False))


def read(p):
    return json.loads(p.read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("dmg", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--previous-version", default="0.3.0")
    parser.add_argument("--new-version", default="0.3.1")
    args = parser.parse_args()
    evidence = {}
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="cp31-") as scratch:
        root = Path(scratch)
        home = root / "home"
        codex = home / ".codex"
        support = root / "pet"
        profile = support / "profiles/main"
        app = home / "Applications/Codex Pet Plus.app"
        mount = root / "dmg"
        mount.mkdir()
        codex.mkdir(parents=True)
        app.parent.mkdir(parents=True)
        env = dict(
            os.environ,
            HOME=str(home),
            CODEX_HOME=str(codex),
            PET_PLUS_HOME=str(support),
        )
        original = b"# fixture\n[features]\nplugins = true\n"
        (codex / "config.toml").write_bytes(original)
        unrelated = codex / "pets/custom-pet/pet.json"
        put(unrelated, {"kept": True})
        put(
            profile / "config.json",
            dict(
                pack="lily",
                characterSchema=1,
                persona="QA lily persona",
                rounds=7,
                placement="off",
                chat=False,
                chatSource="codex",
                whispers=False,
                notifications=False,
                mapping={"working": "review"},
                rolePreferences={
                    "cartethyia": {
                        "persona": "QA cart persona",
                        "rounds": 4,
                        "mapping": {"review": "waiting"},
                    }
                },
            ),
        )
        for role in ("lily", "cartethyia"):
            put(
                profile / "characters" / role / "history.json",
                [dict(user=role, assistant="private " + role)],
            )
            put(
                profile / "characters" / role / "memory.json",
                [dict(user="test " + role)],
            )
        put(support / "onboarding-v3.json", {})
        check(version(args.old) == args.previous_version, "original "+args.previous_version+" bundle")
        copy(args.old, app)
        run(app / "Contents/Resources/configure-app.sh", env=env)
        check(launch(app, env), "original GUI and broker run")
        expected = {
            p.relative_to(profile): p.read_bytes()
            for p in profile.glob("characters/*/*.json")
            if p.name in ("history.json", "memory.json")
        }
        run(
            "hdiutil",
            "attach",
            "-readonly",
            "-nobrowse",
            "-mountpoint",
            mount,
            args.dmg,
        )
        try:
            source = mount / "Codex Pet Plus.app"
            resources = source / "Contents/Resources"
            check(
                version(source) == args.new_version
                and os.readlink(mount / "Applications") == "/Applications",
                "DMG installation layout and version",
            )
            run("codesign", "--verify", "--deep", "--strict", source)
            check(True, "DMG signature verification")
            check(
                {p.name for p in (resources / "pets").iterdir() if p.is_dir()}
                == {"cartethyia", "lily"},
                "only two full packs in DMG",
            )
            check(
                len(read(resources / "character-catalog/roles.json")) == 5,
                "offline catalog lists five optional downloads",
            )
            for variant, label in [
                (source, "upgrade"),
                (args.old, "rollback"),
                (source, "second upgrade"),
            ]:
                copy(variant, app)
                run(app / "Contents/Resources/configure-app.sh", env=env)
                check(launch(app, env), label + " GUI and local broker run")
                cfg = read(profile / "config.json")
                check(
                    cfg["pack"] == "lily"
                    and cfg["persona"] == "QA lily persona"
                    and cfg["rounds"] == 7
                    and cfg["mapping"]["working"] == "review"
                    and cfg["rolePreferences"]["cartethyia"]["persona"]
                    == "QA cart persona",
                    label + " role settings and mapping preserved",
                )
                check(
                    all(
                        (profile / name).read_bytes() == content
                        for name, content in expected.items()
                    ),
                    label + " separate histories and memories preserved",
                )
            check(
                (support / "backup/config.before").read_bytes() == original,
                "registration kept original Codex backup",
            )
            check(
                Path(os.readlink(support / "active-app")).resolve() == app.resolve(),
                "uninstall limited to disposable app",
            )
            run("bash", support / "installer/uninstall.sh", "--local-only", env=env)
            check(
                not app.exists() and not support.exists(),
                "uninstall removed program and fixture support",
            )
            check(
                (codex / "config.toml").read_bytes() == original
                and read(unrelated) == {"kept": True},
                "Codex config and unrelated pet restored",
            )
        finally:
            run("hdiutil", "detach", mount)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(evidence, indent=2) + "\n")
    print(len(evidence), "DMG upgrade checks passed")
