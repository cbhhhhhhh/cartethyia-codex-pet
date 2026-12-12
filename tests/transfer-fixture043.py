"""Make or verify a cross-platform 0.4.3 example using synthetic records only."""

import base64
import json
import os
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import characters as c
import reminders
import vault


def synthetic(file):
    main = vault.profile("parity")
    roster = {"cartethyia": "你好，卡提。", "phrolova": "你好，弗洛洛。"}
    prefs = {
        key: dict(persona=text, rounds=6 + i, mapping={"working": "running"})
        for i, (key, text) in enumerate(roster.items())
    }
    c.put(
        main / "config.json",
        dict(
            characterSchema=1,
            rolePreferences=prefs,
            pack="phrolova",
            **prefs["phrolova"],
            size=140,
            chat=True,
            chatSource="codex",
            notifications=True,
            apiKeyEnv="EXCLUDED_FIXTURE_FIELD",
            x=8000,
            y=-8000,
            placement="desktop",
        ),
    )
    shipped = main.parent.parent / "characters"
    img = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    for i, (role, persona) in enumerate(roster.items()):
        version = "2.2.0" if i == 0 else "2.1.0"
        slot = shipped / role
        c.put(slot / "versions" / version / "character.json", dict(id=role, version=version))
        c.put(slot / "current.json", dict(version=version))
        folder = main / "characters" / role
        picture = folder / "images/fixture.png"
        picture.parent.mkdir(parents=True)
        picture.write_bytes(img)
        pair = dict(
            id=str(uuid.UUID(int=50 + i)),
            user=persona,
            assistant="收到，" + role,
            pack=role,
            image=str(picture),
        )
        for name in ("history", "memory"):
            c.put(folder / (name + ".json"), [pair])
    with reminders.db(c.support()) as db:
        db.execute(
            "INSERT INTO reminder VALUES(?,?,?,?,?,?)",
            (str(uuid.UUID(int=23)), "示例待办", 946684800, "", 0, 0),
        )
    vault.export("parity", "*", "settings,persona,model,memory,history,images,tasks", file)


def verify(file):
    data, images = vault.inspect(file)
    settings = data["settings"]
    assert len(images) == 1
    assert "EXCLUDED_FIXTURE_FIELD" not in json.dumps(data)
    assert settings["pack"] == "phrolova" and "x" not in settings and "y" not in settings
    out = vault.restore(file, "restored", True)
    assert out["added"] == 1 and not reminders.pending(c.support())
    dest = vault.profile("restored")
    after = c.read(dest / "config.json")
    assert after["pack"] == "cartethyia" and after["pendingPackRestore"] == "phrolova"
    assert after["rounds"] == 6 and after["rolePreferences"]["phrolova"]["rounds"] == 7
    assert not after["chat"] and not after["whispers"]
    for r in ["cartethyia", "phrolova"]:
        for kind in ("memory", "history"):
            row = c.read(dest / "characters" / r / (kind + ".json"))[0]
            assert row["pack"] == r and row["assistant"] == "收到，" + r
            assert Path(row["image"]).read_bytes() == next(iter(images.values()))
    assert vault.restore(file, "restored-copy", True)["added"] == 0
    print("Synthetic transfer verified")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        os.environ["CODEX_HOME"] = str(root / "codex")
        os.environ["PET_PLUS_HOME"] = str(root / "author")
        sample = ROOT / "docs/qa/0.4.3/parity.petbackup"
        if "--generate" in sys.argv:
            synthetic(sample)
        os.environ["PET_PLUS_HOME"] = str(root / "reader")
        if len(sys.argv) > 1 and sys.argv[1] != "--generate":
            sample = Path(sys.argv[1])
        verify(sample)
