"""Sign the public, versioned catalogs offline. No private key in the app or repository."""

import argparse
import base64
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sign(path, key):
    raw = subprocess.check_output(["openssl", "dgst", "-sha256", "-sign", str(key), str(path)])
    subprocess.run(
        [
            "openssl",
            "dgst",
            "-sha256",
            "-verify",
            str(ROOT / "src/catalog-key.pem"),
            "-signature",
            "/dev/stdin",
            str(path),
        ],
        input=raw,
        check=True,
    )
    Path(str(path) + ".sig").write_bytes(base64.b64encode(raw) + b"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--key", type=Path, default=Path.home() / ".local/share/codex-pet-plus-release/catalog.pem"
    )
    parser.add_argument("--app", type=Path)
    args = parser.parse_args()
    path = ROOT / "characters/index-043.json"
    if args.app:
        path = ROOT / "characters/macos.json"
        v = args.app.name.split("-")[3]
        assert args.app.name == f"Codex-Pet-Plus-{v}-macOS-arm64.dmg"
        asset = dict(
            file=args.app.name,
            bytes=args.app.stat().st_size,
            sha256=hashlib.sha256(args.app.read_bytes()).hexdigest(),
            url=f"https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v{v}/{args.app.name}",
        )
        path.write_text(
            json.dumps(
                dict(
                    schemaVersion=2,
                    platform="macos-arm64",
                    minimumPlayer="0.4.3",
                    version=v,
                    notes="按需安装高清与网页资源。支持断点续传、本地备份、连接诊断和角色存储管理。",
                    asset=asset,
                ),
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
    sign(path, args.key)
