"""Offline integration test for all Mac release archives. Does not touch installed profiles."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import characters as c
import distribution as d
import packparts as pp


def run(packages, out):
    catalog = d.verified(d.PIN.read_bytes(), Path(str(d.PIN) + ".sig").read_bytes().strip())
    results = {}
    with tempfile.TemporaryDirectory(dir=out.parent) as scratch:
        decoder = Path(scratch) / "decoder"
        subprocess.run(
            ["swiftc", "-O", "-parse-as-library", "tests/decode043.swift", "-o", decoder], check=True
        )
        for rec in catalog["characters"]:
            name = rec["id"]
            with tempfile.TemporaryDirectory(dir=scratch) as folder:
                dest = Path(folder)
                sizes = {}
                for kind in ["standard", "hd", "web"]:
                    item = d.packages(rec, kind)
                    archive = packages / item["file"]
                    assert (
                        archive.stat().st_size == item["bytes"] and c.digest(archive) == item["sha256"]
                    )
                    root = dest / kind
                    assert pp.stamp(pp.extract(archive, root)) == item["manifest"]
                    sizes[kind] = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
                    if kind == "standard":
                        info = c.validate(root)
                        assert info["timeline"] == rec["timeline"] and info["id"] == name
                        assert not (root / "classic").exists()
                    else:
                        assert pp.validate_part(dest / "standard", root) == kind
                book = c.read(dest / "standard/pet-plus.json")
                clips = list(book["clips"].values())
                assert len(clips) == 51 and sum(not s.get("system") for s in clips) == 12
                assert len([s for s in clips if "gazeIndex" in s["film"]]) == 16
                result = subprocess.check_output([decoder, dest], text=True)
                samples = json.loads(result)
                assert set(samples.values()) == {sum(s["frames"] for s in clips)}
                results[name] = {"clips": len(clips), "frames": samples, "installedBytes": sizes}
                out.write_text(json.dumps(results, indent=2) + "\n")
                print(name, samples, flush=True)
    assert len(results) == 7


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
