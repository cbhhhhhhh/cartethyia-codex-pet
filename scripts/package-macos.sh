#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-}" in "") scripts/build.sh;; --built-app) :;; *) echo "Usage: package-macos.sh [--built-app]" >&2;exit 2;; esac
app=".build/Codex Pet Plus.app"
codesign --verify --strict --deep "$app"
version=$(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' "$app/Contents/Info.plist")
out="$PWD/dist/$version"
mkdir -p "$out"
staging=$(mktemp -d .build/dmg.XXXXXXXX)
trap 'rm -rf "$staging"' EXIT
mkdir "$staging/layout"
ditto --norsrc --noextattr --noacl "$app" "$staging/layout/Codex Pet Plus.app"
ln -s /Applications "$staging/layout/Applications"
cp docs/INSTALL-macOS.md "$staging/layout/Read Me.md"
name="Codex-Pet-Plus-$version-macOS-arm64.dmg"
hdiutil create -ov -fs HFS+ -format UDZO -imagekey zlib-level=7 -volname "Codex Pet Plus $version" -srcfolder "$staging/layout" "$staging/$name"
hdiutil verify "$staging/$name"
mv -f "$staging/$name" "$out/$name"
(cd "$out" && shasum -a 256 "$name" > "$name.sha256")
echo "$out/$name"
