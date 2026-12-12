#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .build
stage=$(mktemp -d ".build/app.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
app="$stage/Codex Pet Plus.app/Contents"
mkdir -p "$app"/{MacOS,Resources}
swiftc -target arm64-apple-macos27.2 -O -swift-version 5 src/*.swift -o "$app/MacOS/Companion"
swiftc -target arm64-apple-macos27.2 -O scripts/pet-place.swift -o "$app/MacOS/pet-place"
clang -target arm64-apple-macos27.2 -Os -fobjc-arc -Wno-incompatible-pointer-types -framework Foundation src/hook.m -o "$app/MacOS/pet-hook"
swiftc -parse-as-library -target arm64-apple-macos27.2 -O -swift-version 5 scripts/preview-check.swift -o "$app/MacOS/pet-preview-check"
codesign --force --sign - "$app/MacOS/pet-preview-check"
cp src/catalog-key.pem characters/index-043.json characters/index-043.json.sig "$app/Resources/"
python3 -B scripts/stage_film.py "$app/Resources/pets/cartethyia"
mkdir "$app/Resources/character-catalog"
cp characters/catalog/*.webp "$app/Resources/character-catalog/"
for f in docs/qa/0.4.2/*/handoff.mp4; do
  role=$(basename "$(dirname "$f")")
  if [[ $role != cartethyia ]];then cp "$f" "$app/Resources/character-catalog/$role.mp4";fi
done
cp characters/catalog/roles-043.json "$app/Resources/character-catalog/roles.json"
cp art/PetPlus.icns "$app/Resources/"
cp LICENSE NOTICE "$app/Resources/"
source scripts/python-runtime.sh
source scripts/download.sh
mkdir -p .runtime
fetch_checked "$python_url" .runtime/python-runtime.tar.gz "$python_sha"
cp .runtime/python-runtime.tar.gz "$app/Resources/"
cp scripts/{pet-python,configure-app.sh,python-runtime.sh,macos-env.sh,plugin.py,stop-windows.py} uninstall.sh "$app/Resources/"
chmod +x "$app/Resources/configure-app.sh"
for file in src/*.py; do [[ "$file" == src/chat.py || "$file" == src/win_credentials.py ]] || cp "$file" "$app/Resources/"; done
cp src/en.json src/companions.json src/api-prices.json "$app/Resources/"
mkdir "$app/Resources/web"
cp src/web/{index.html,stage.js,stage.css,phrases.js,motion.js,motion-stage.js,film-stage.js} "$app/Resources/web/"
python3 - "$app/Info.plist" <<'PY'
import plistlib,sys
with open(sys.argv[1],'wb') as f:
 plistlib.dump(dict(CFBundleIdentifier='local.cartethyia.petplus',CFBundleName='Codex Pet Plus',CFBundleExecutable='Companion',CFBundlePackageType='APPL',CFBundleShortVersionString='0.7.0',CFBundleVersion='20',LSMinimumSystemVersion='27.2',CFBundleInfoDictionaryVersion='6.0',CFBundleDisplayName='Codex Pet Plus',CFBundleIconFile='PetPlus.icns',CFBundleIconName='PetPlus',NSMicrophoneUsageDescription='按住话筒时在本机识别语音。',NSSpeechRecognitionUsageDescription='将语音在本机转换为对话草稿。',LSUIElement=True,NSHighResolutionCapable=True),f)
PY
codesign --force --sign - "$stage/Codex Pet Plus.app"
codesign --verify --deep --strict "$stage/Codex Pet Plus.app"
if [[ -e ".build/Codex Pet Plus.app" ]]; then mv ".build/Codex Pet Plus.app" "$stage/previous.app"; fi
mv "$stage/Codex Pet Plus.app" .build/
