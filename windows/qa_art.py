"""Decode every installed frame in Qt and compare the pet's rendered frames to the release art."""

import sys
from pathlib import Path
import json, hashlib, time
from unittest.mock import patch
from collections import Counter

repo = Path(__file__).resolve().parents[1]
install = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(install / "windows"), str(install / "src")]
from common import read
from pet import Pet
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage, QPixmap, QPainter, QColor, QFont
from PySide6.QtWidgets import QApplication
from dialogue import gallery

app = QApplication([])
cfg = read(install / "examples/config.json", {})
cfg.update(randomActions=False)
pet = Pet(cfg)
pet.show()
app.processEvents()
manifest = repo / "art/performances"
assert pet.cliproot == install / "art/pets/cartethyia"
for original in (manifest / "pet-plus.json", repo / "art/pets/cartethyia/pet.json"):
    expected = original.read_bytes().replace(b"\r\n", b"\n")
    assert expected == (pet.cliproot / original.name).read_bytes()
catalog = json.loads((repo / "art/repertoire.json").read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def raw(p):
    im = p.toImage().convertToFormat(QImage.Format_RGBA8888)
    return hashlib.sha256(bytes(im.constBits())).hexdigest()


metrics = []
seen = set()
travel = {}


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.004)


durations=Counter()
sheet = None
for number, item in enumerate(catalog):
    name = item["title"]
    spec = pet.clips[name]
    relative = Path("clips", item["id"] + ".webp")
    assert Path(spec["file"]) == relative and digest(manifest / relative) == digest(
        pet.cliproot / relative
    )
    atlas = QPixmap(str(manifest / relative))
    count = spec["frames"]
    assert count == 24 and not atlas.isNull()
    ref = [
        atlas.copy(i * (atlas.width() // count), 0, atlas.width() // count, atlas.height())
        for i in range(count)
    ]
    pet.play(name)
    duration=round(pet.until-pet.started,2)
    assert duration==round(len(spec["timeline"])/spec["fps"],2)
    durations[duration]+=1
    assert atlas.width()==24*288 and atlas.height()==312 and spec["fps"]==12
    actual=[raw(frame) for frame in ref]
    # Each authored tick runs through the native QPixmap extraction used by paintEvent.
    with patch("pet.time.monotonic") as clock:
        for tick, index in enumerate(spec["timeline"]):
            clock.return_value=pet.started+(tick+.25)/spec["fps"]
            assert raw(pet.image())==actual[index], (name,tick,index)
    poses=(0,6,12,20)
    assert len({actual[i] for i in poses})==4 and tuple(actual) not in seen
    seen.add(tuple(actual))
    metrics.append(dict(name=name,unique=len(set(actual)),key_poses=4,ticks=len(spec["timeline"])))
    cell = number % 18
    if cell == 0:
        sheet = QImage(1260, 9 * 134, QImage.Format_RGB32)
        sheet.fill(QColor("#f3f0eb"))
    p = QPainter(sheet)
    p.setFont(QFont("Microsoft YaHei UI", 10))
    p.setPen(QColor("#25373e"))
    x, y = (cell % 2) * 630, (cell // 2) * 134
    p.drawText(x + 10, y + 15, name)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    for k, i in enumerate(poses):
        p.drawPixmap(QRect(x + k * 151 + 16, y + 18, 103, 112), ref[i])
    p.end()
    if cell == 17 or number == len(catalog) - 1:
        sheet.save(str(out / f"poses-{number//18+1}.jpg"), quality=91)
    if "travel" in spec:
        pet.move(pet.bounds().center() - pet.rect().center())
        start = pet.pos()
        pet.play(name)
        positions = []
        for _ in range(round(duration*10)+3):
            pump(0.1)
            positions.append(pet.pos())
        dx = max(abs(p.x() - start.x()) for p in positions)
        assert dx >= 50
        if spec["travel"] == "return":
            assert (pet.pos() - start).manhattanLength() <= 1
        travel[name] = dict(
            motion=spec["travel"], max_dx=dx, max_dy=max(abs(p.y() - start.y()) for p in positions)
        )
pictures = gallery(out)
assert len(pictures) == 10 and all(
    digest(Path(p["file"])) == digest(repo / "src/web/portraits" / (k + ".png"))
    for k, p in pictures.items()
)
report = dict(
    clips=len(metrics),
    frames=24 * len(metrics),
    key_poses=4 * len(metrics),
    minimum_unique=min(x["unique"] for x in metrics),
    pixels_match_original_for_all_frames=True,
    matched_file_orientation=True,
    portraits=len(pictures),
    travel=travel,
    duration_counts=dict(durations),timeline_ticks=sum(x["ticks"] for x in metrics),
)
assert len(metrics)==109 and len(travel)==7 and len(durations)==6
for name,expected in (("character",187),("dialogue",12)):
    reference=repo/"docs/qa/0.2.2"/(name+"-sha256.txt")
    entries=[]
    for line in reference.read_text().splitlines():
        sha,rel=line.split("  ",1)
        target=pet.cliproot/rel if name=="character" else install/("art" if rel=="repertoire.json" else "src")/rel
        assert digest(target)==sha,rel
        entries.append(rel)
    assert len(entries)==expected
    report[name+"_hashes"]=len(entries)
assert pet.tiles is not None and len(list(pet.tiles.glob("*.webp")))==74
(out / "art.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
print(json.dumps(report), flush=True)
