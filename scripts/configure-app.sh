#!/bin/bash
# Register the installed bundle on this Mac after the user finishes onboarding.
set -euo pipefail
umask 077
resources=$(cd "$(dirname "$0")" && pwd -P)
contents=$(dirname "$resources")
app=$(dirname "$contents")
base=${PET_PLUS_HOME:-"$HOME/Library/Application Support/CodexPetPlus"}
cfg=${CODEX_HOME:-"$HOME/.codex"}/config.toml
mkdir -p "$base/runtime"
if [[ "${1:-}" != --locked ]]; then
  exec /usr/bin/lockf -k -t 60 "$base/runtime/setup.lock" "$resources/configure-app.sh" --locked "$@"
fi
shift
source "$resources/macos-env.sh"
source "$resources/python-runtime.sh"
mkdir -p "$base/runtime" "$base/backup"
if [[ ! -x "$base/runtime/cpython-$python_build/bin/python3" || ! -x "$base/runtime/python/bin/python3" ]]; then
 install_python_runtime "$resources/python-runtime.tar.gz" "$base/runtime" >/dev/null
fi
[[ "${1:-}" != --runtime ]] || exit 0
cli=$(find_codex)
# Pay macOS first-execution verification during setup, outside the first real hook.
"$contents/MacOS/pet-hook" </dev/null >/dev/null
if [[ ! -e "$base/owned" ]]; then
 if [[ -e "$cfg" ]] && grep -Eq '^\[(marketplaces\.cartethyia-local|plugins\."pet-plus@cartethyia-local")\]' "$cfg"; then
  echo "同名插件由另一安装管理，请先核对其来源。" >&2; exit 1
 fi
 [[ ! -f "$cfg" ]] || cp -p "$cfg" "$base/backup/config.before"
 touch "$base/owned"
fi
# Cached Codex plugin manifests may outlive the installation pathname.
ln -s "$app" "$base/.active-app-$$"
mv -fh "$base/.active-app-$$" "$base/active-app"
"$resources/pet-python" -B "$resources/plugin.py" "$base/marketplace" "$base/active-app/Contents"
before=$(mktemp "$base/backup/.before.XXXXXX")
[[ ! -f "$cfg" ]] || cp -p "$cfg" "$before"
if ! grep -Fqx '[marketplaces.cartethyia-local]' "$cfg" 2>/dev/null; then
 "$cli" plugin marketplace add "$base/marketplace"
fi
cache=${CODEX_HOME:-"$HOME/.codex"}/plugins/cache/cartethyia-local/pet-plus/1.1.0/.codex-plugin/plugin.json
if [[ ! -f "$cache" ]] || ! grep -Fqx '[plugins."pet-plus@cartethyia-local"]' "$cfg" 2>/dev/null; then
 "$cli" plugin add pet-plus@cartethyia-local
fi
if [[ ! -f "$base/backup/config.after" || ! -f "$base/registered" ]]; then cp -p "$cfg" "$base/backup/config.after"; fi
if [[ -s "$before" ]] && ! cmp -s "$before" "$cfg"; then mv "$before" "$base/backup/config.pre-setup-$(date +%s)-$$"; else rm -f "$before"; fi
touch "$base/registered"
mkdir -p "$base/installer/scripts" "$base/installer/src"
cp "$resources/uninstall.sh" "$base/installer/"
cp "$resources/"{macos-env.sh,stop-windows.py} "$base/installer/scripts/"
cp "$resources/preference.py" "$base/installer/src/"
echo "本机 Codex 插件已注册。"
