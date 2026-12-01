#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
dest=${PET_APP_DEST:-"$HOME/Applications/Codex Pet Plus.app"}
launch=true
sync_native=false
for arg in "$@"; do
 case "$arg" in --no-launch) launch=false;; --sync-native) sync_native=true;; --events|--full) :;; *) echo "用法 ./install.sh [--no-launch] [--sync-native]" >&2; exit 2;; esac
done
scripts/build.sh
mkdir -p "$(dirname "$dest")"
staging=$(mktemp -d "$(dirname "$dest")/.pet-plus.XXXXXX")
trap 'rm -rf "$staging"' EXIT
ditto ".build/Codex Pet Plus.app" "$staging/new.app"
codesign --verify --deep --strict "$staging/new.app"
if [[ -e "$dest" ]]; then
 [[ "$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$dest/Contents/Info.plist")" == local.cartethyia.petplus ]] || exit 1
 /usr/bin/python3 -B scripts/stop-windows.py "$dest"
 mv "$dest" "$staging/previous.app"
fi
if ! mv "$staging/new.app" "$dest"; then [[ ! -d "$staging/previous.app" ]] || mv "$staging/previous.app" "$dest"; exit 1; fi
if $sync_native; then
 "$dest/Contents/Resources/configure-app.sh" --runtime
 "$dest/Contents/Resources/pet-python" -B "$dest/Contents/Resources/preference.py" enable-sync
fi
if $launch; then open "$dest"; fi
echo "已安装 $dest。首次启动时在向导中连接本机 Codex。"
