#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
out="$PWD/.build/film-test"
mkdir -p "$out/home" "$out/codex/pets"
export PET_PLUS_HOME="$out/home" CODEX_HOME="$out/codex"
role=${1:-"$PWD/.build/Codex Pet Plus.app/Contents/Resources/pets/cartethyia"}
[[ -f "$role/character.json" ]]
ln -sfn "$role" "$CODEX_HOME/pets/cartethyia"
ln -sfn "$PWD/art/pets/lily" "$CODEX_HOME/pets/lily"
files=()
for file in src/*.swift;do [[ "$file" == src/main.swift ]] || files+=("$PWD/$file");done
swiftc -O -swift-version 5 -target arm64-apple-macos27.2 "${files[@]}" tests/film/*.swift -o "$out/check"
for check in joins decode window;do "$out/check" "$check";done
