#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
folder=${1:-"$PWD/.build/motion-window-qa"}
mkdir -p "$folder"
folder=$(cd "$folder" && pwd)
export PET_PLUS_HOME="$folder/pet-home" CODEX_HOME="$folder/codex-home"
mkdir -p "$PET_PLUS_HOME" "$CODEX_HOME"
sources=()
for file in src/*.swift; do
  if [[ "$file" != src/main.swift ]]; then sources+=("$file"); fi
done
swiftc -O -swift-version 5 -target arm64-apple-macos27.2 \
  "${sources[@]}" tests/motion032/*.swift -o "$folder/renderer"
"$folder/renderer" audit "$folder/native.json"
"$folder/renderer" surface-parity "$folder/screenshots"
"${PET_PLUS_TEST_PYTHON:-python3}" tests/motion-surface-parity.py \
  "$folder/screenshots" "$folder/surface-parity.json"
