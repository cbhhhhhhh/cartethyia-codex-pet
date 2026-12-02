#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
production=${1:-".build/Codex Pet Plus.app"}
export PET_PLUS_QA="${PET_PLUS_QA:-$PWD/.build/030/native}"
mkdir -p "$PET_PLUS_QA"
scratch=$(mktemp -d /tmp/cp3.XXXXXXXX)
trap 'rm -rf "$scratch"' EXIT
export PET_PLUS_HOME="$scratch/data" CODEX_HOME="$scratch/codex"
mkdir -p "$PET_PLUS_HOME/profiles/main" "$CODEX_HOME"
harness="$scratch/Test.app/Contents"
mkdir -p "$harness"/{MacOS,Resources}
cp "$production/Contents/Info.plist" "$harness/"
/usr/libexec/PlistBuddy -c 'Set CFBundleIdentifier local.cartethyia.qa030' "$harness/Info.plist"
cp -cR "$production/Contents/Resources/." "$harness/Resources/"
cp "$production/Contents/MacOS/"{pet-hook,pet-place} "$harness/MacOS/"
swift=(src/*.swift); files=();for s in "${swift[@]}";do [[ "$s" == src/main.swift ]] || files+=("$s");done
swiftc -O -swift-version 5 "${files[@]}" tests/native030/main.swift -o "$harness/MacOS/Companion"
codesign --force --sign - "$scratch/Test.app"
"$harness/Resources/configure-app.sh" --runtime
python3 - <<'PY'
import json,os
from pathlib import Path
p=Path(os.environ["PET_PLUS_HOME"])/"profiles/main"
(p/"config.json").write_text(json.dumps(dict(persona="旧档专属人设",chatSource="local",chat=True,whispers=True,model="legacy.gguf")))
(p/"history.json").write_text(json.dumps([dict(user="old-cart",assistant="old-reply")]))
PY
"$harness/MacOS/Companion"
