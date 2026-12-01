#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .build/qa
scratch=$(mktemp -d /tmp/cppqa.XXXXXXXX)
fixture_pid=""
cleanup() {
  if [[ -n "$fixture_pid" ]]; then kill "$fixture_pid" 2>/dev/null || true; fi
  rm -rf "$scratch"
}
trap cleanup EXIT
out="$scratch/Test.app/Contents"
mkdir -p "$out/MacOS" "$out/Resources" "$scratch/data"
export PET_PLUS_CLI_TEST="$PWD/tests/local-codex.py"
export PET_PLUS_HOME="$scratch/data" CODEX_HOME="$scratch/codex" PET_PLUS_PREVIEW="$scratch/native-preview.png"
# A short socket path is necessary on macOS.
if (( ${#PET_PLUS_HOME} > 80 )); then echo "测试目录过长" >&2; exit 1; fi
cp ".build/Codex Pet Plus.app/Contents/Info.plist" "$out/"
/usr/libexec/PlistBuddy -c 'Set CFBundleIdentifier local.cartethyia.test' "$out/Info.plist"
swiftc -O -swift-version 5 $(find src -name "*.swift" ! -name main.swift) tests/native/Release022.swift tests/native/main.swift -o "$out/MacOS/Companion"
clang -Os -DPET_PLUS_TEST -fobjc-arc -Wno-incompatible-pointer-types -framework Foundation src/hook.m -o "$out/MacOS/pet-hook"
cp -cR ".build/Codex Pet Plus.app/Contents/Resources/." "$out/Resources/"
cp tests/fixtures/behavior-0.2.2.json "$out/Resources/behavior-fixture.json"
cp ".build/Codex Pet Plus.app/Contents/MacOS/pet-place" "$out/MacOS/"
"$out/Resources/configure-app.sh" --runtime
ln -s "$scratch/Test.app" "$PET_PLUS_HOME/active-app"
echo '{}' > "$PET_PLUS_HOME/onboarding-v3.json"
python3 -B tests/fixtures/native-chat.py "$PET_PLUS_HOME/profiles/main/config.json" &
fixture_pid=$!
for ((i=0;i<60;i++)); do [[ ! -s "$PET_PLUS_HOME/profiles/main/config.json" ]] || break; sleep 0.05; done
codesign --force --sign - "$scratch/Test.app"
"$out/MacOS/Companion" release022 > .build/qa/release022.json
if [[ "${1:-}" == "--release022" ]]; then exit 0; fi
rm -f .build/native.json .build/native-exercise.log
open -n -W -a "$scratch/Test.app" --env "PET_PLUS_HOME=$PET_PLUS_HOME" --env "CODEX_HOME=$CODEX_HOME" --env "PET_PLUS_PREVIEW=$PET_PLUS_PREVIEW" --stdout "$scratch/qa.json" --stderr "$scratch/qa.log" --args exercise
cp "$scratch/qa.json" .build/native.json
cp "$scratch/qa.log" .build/native-exercise.log
[[ -s .build/native.json ]] || { cat .build/native-exercise.log >&2; exit 1; }
cp "$PET_PLUS_PREVIEW" .build/native-preview.png
for card in "$scratch"/pet-preview-*.png; do [[ ! -f "$card" ]] || cp "$card" .build/qa/; done
"$out/MacOS/Companion" restore > .build/restore.json
"$out/MacOS/Companion" real-cli > .build/real-cli.json
"$out/MacOS/Companion" release021 > .build/qa/release021.json
"$out/MacOS/Companion" recovery > .build/qa/recovery.json
if [[ "${1:-}" == "--preview" ]]; then
 "$out/MacOS/Companion" actions > .build/v2-animation-qa.json
 cp "$scratch/v2-actions.gif" docs/v2-actions.gif
fi
python3 - <<'PY'
import json,pathlib
root=pathlib.Path('.build')
d=dict(json.loads((root/'native.json').read_text()),**json.loads((root/'restore.json').read_text()),**json.loads((root/'real-cli.json').read_text()))
pathlib.Path('.build/qa/native.json').write_text(json.dumps(d,indent=2,sort_keys=True))
print(json.dumps(d,indent=2))
PY
