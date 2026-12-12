#!/bin/bash
# Profile the actual release app with one visible standard character and no other activity.
set -euo pipefail
cd "$(dirname "$0")/.."
out="$PWD/.build/070"
work=$(mktemp -d /tmp/idle070.XXXXXXXX)
pid=""
cleanup() {
  if [[ -n "$pid" ]]; then kill -TERM "$pid" 2>/dev/null || true;wait "$pid" || true;fi
  rm -rf "$work"
}
trap cleanup EXIT
export CODEX_HOME="$work/codex" PET_PLUS_HOME="$work/data" PET_PLUS_TEST_DISPOSABLE=1
app="$work/Codex Pet Plus.app"
mkdir -p "$PET_PLUS_HOME/profiles/main" "$CODEX_HOME"
cp -cR ".build/Codex Pet Plus.app" "$app"
ln -s "$app" "$PET_PLUS_HOME/active-app"
"$app/Contents/Resources/configure-app.sh" --runtime
echo '{}' > "$PET_PLUS_HOME/onboarding-v3.json"
echo '{"x":156,"y":210,"pack":"cartethyia","characterSchema":1,"randomActions":false,"placement":"desktop","whispers":false,"notifications":false,"chat":false,"fullResolution":false}' > "$PET_PLUS_HOME/profiles/main/config.json"
"$app/Contents/MacOS/Companion" --background >"$work/test.log" 2>&1 &
pid=$!
sleep 4
python3 -B tests/soak-mac043.py "$app" "$out/$1.json" --support "$PET_PLUS_HOME" --seconds "${2:-180}" --version 0.7.0
