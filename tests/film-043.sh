#!/bin/bash
# Exercise the Mac GUI, individual tracks and the same state transitions used by 0.4.2.
set -euo pipefail
cd "$(dirname "$0")/.."
product="$PWD/.build/Codex Pet Plus.app/Contents"
release="${CPP_TEST_RELEASE:-043}"
out="$PWD/.build/$release/film"
packs="${PET_PLUS_PACKS:-$PWD/dist/$release-packs}"
mkdir -p "$out"
sandbox=$(mktemp -d /tmp/cpp043.XXXXXXXX)
trap 'rm -rf "$sandbox"' EXIT
export PET_PLUS_HOME="$sandbox/data" CODEX_HOME="$sandbox/codex" PET_PLUS_TEST_DISPOSABLE=1
mkdir -p "$PET_PLUS_HOME/profiles/main" "$CODEX_HOME/pets"
ln -s "$product/Resources/pets/cartethyia" "$CODEX_HOME/pets/cartethyia"
ln -s "$PWD/art/pets/lily" "$CODEX_HOME/pets/classic-sample"
"$product/Resources/configure-app.sh" --runtime
files=()
for file in src/*.swift;do [[ "$file" == src/main.swift ]] || files+=("$file");done
swiftc -O -swift-version 5 -target arm64-apple-macos27.2 "${files[@]}" tests/film/*.swift -o "$out/check"
roles=("$@")
if [[ $# == 0 ]]; then roles=(cartethyia phrolova lily phoebe sigrika denia shorekeeper);fi
for role in "${roles[@]}";do
  export FILM_TEST_ROLE="$role"
  mkdir -p "$out/$role"
  for package in "$packs/$role"-*-mac.petpack "$packs/$role"-*-hd.petpart;do
    "$product/Resources/pet-python" -B "$product/Resources/maintenance.py" import "$package"
  done
  "$out/check" joins
  "$out/check" window
  "$out/check" host "$out/$role"
  "$out/check" travel "$out/$role/travel.json"
  echo "PASS $role"
done
