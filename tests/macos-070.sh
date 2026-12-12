#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
production=${1:-".build/Codex Pet Plus.app"}
export PET_PLUS_QA="${PET_PLUS_QA:-$PWD/.build/070/native}"
mkdir -p "$PET_PLUS_QA"
scratch=$(mktemp -d /tmp/cp43.XXXXXXXX)
trap 'rm -rf "$scratch"' EXIT
export PET_PLUS_HOME="$scratch/data" CODEX_HOME="$scratch/codex" PET_PLUS_TEST_DISPOSABLE=1
mkdir -p "$PET_PLUS_HOME/profiles/main" "$CODEX_HOME"
harness="$scratch/Test.app/Contents"
mkdir -p "$harness"/{MacOS,Resources}
cp "$production/Contents/Info.plist" "$harness/"
/usr/libexec/PlistBuddy -c 'Set CFBundleIdentifier local.cartethyia.qa070' "$harness/Info.plist"
cp -cR "$production/Contents/Resources/." "$harness/Resources/"
cp "$production/Contents/MacOS/"{pet-hook,pet-place,pet-preview-check} "$harness/MacOS/"
swift=(src/*.swift); files=();for s in "${swift[@]}";do [[ "$s" == src/main.swift ]] || files+=("$s");done
swiftc -Onone -swift-version 5 "${files[@]}" tests/native070/main.swift -o "$harness/MacOS/Companion"
codesign --force --sign - "$scratch/Test.app"
"$harness/Resources/configure-app.sh" --runtime
export PET_PLUS_PACKS="$PWD/dist/070-packs"
echo '{}' > "$PET_PLUS_HOME/onboarding-v3.json"
echo '{"pack":"cartethyia","placement":"desktop","characterSchema":1,"randomActions":false}' >"$PET_PLUS_HOME/profiles/main/config.json"
python3 -B tests/metric-fixtures.py
"$harness/MacOS/Companion" --background
