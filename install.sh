#!/bin/bash
# Builds and installs the permission buddy into ~/.claude/permission-buddy
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
TARGET="$HOME/.claude/permission-buddy"
mkdir -p "$TARGET/web/dist"

cd "$HERE/build"
[ -d node_modules/three ] || npm install three esbuild
NODE_PATH="$HERE/build/node_modules" npx esbuild "$HERE/web/main.js" --bundle --format=iife --minify --loader:.glb=dataurl --outfile="$HERE/web/dist/buddy.js"

# A small .app bundle, so macOS asks for microphone / speech access for the buddy itself.
APP="$TARGET/PermissionBuddy.app"
mkdir -p "$APP/Contents/MacOS"
swiftc -O "$HERE/BuddyApp.swift" -o "$APP/Contents/MacOS/PermissionBuddy" \
  -framework Cocoa -framework WebKit -framework Carbon -framework AVFoundation -framework Speech
cp "$HERE/app/Info.plist" "$APP/Contents/Info.plist"
codesign --force --sign - "$APP" >/dev/null 2>&1 || true
rm -f "$TARGET/PermissionBuddy"   # the old bare binary
pkill -x PermissionBuddy 2>/dev/null || true

cp "$HERE/web/index.html" "$HERE/web/picker.html" "$HERE/web/defaults.js" "$TARGET/web/"
mkdir -p "$TARGET/web/previews" && cp "$HERE/web/previews/"*.png "$TARGET/web/previews/"
cp "$HERE/web/dist/buddy.js" "$TARGET/web/dist/"
[ -f "$HERE/web/sprite.js" ] && cp "$HERE/web/sprite.js" "$TARGET/web/"
cp "$HERE/speak.py" "$HERE/trigger.sh" "$HERE/chatterbox_server.py" "$HERE/kokoro_characters.py" "$HERE/set_character.sh" "$HERE/ask.py" "$TARGET/"
chmod +x "$TARGET/trigger.sh" "$TARGET/speak.py" "$TARGET/set_character.sh"
[ -f "$TARGET/config.json" ] || echo '{"fallback_say_voice": "Rishi"}' > "$TARGET/config.json"

mkdir -p "$HOME/.claude/hooks"
cp "$HERE/hook/permission-nag.sh" "$HERE/hook/permission-request.py" "$HOME/.claude/hooks/"
chmod +x "$HOME/.claude/hooks/permission-nag.sh" "$HOME/.claude/hooks/permission-request.py"
python3 -I "$HERE/install_hooks.py"
open -g "$APP"
echo "Installed. Menu bar: Pick your buddy / Ask buddy (Ctrl-Shift-A). Test:  $TARGET/trigger.sh permission 'test'   then   $TARGET/trigger.sh clear"
