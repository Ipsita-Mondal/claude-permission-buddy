#!/bin/bash
# Builds and installs the permission buddy into ~/.claude/permission-buddy
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
TARGET="$HOME/.claude/permission-buddy"
mkdir -p "$TARGET/web/dist"

cd "$HERE/build"
[ -d node_modules/three ] || npm install three esbuild
NODE_PATH="$HERE/build/node_modules" npx esbuild "$HERE/web/main.js" --bundle --format=iife --minify --loader:.glb=dataurl --outfile="$HERE/web/dist/buddy.js"

swiftc -O "$HERE/BuddyApp.swift" -o "$TARGET/PermissionBuddy" -framework Cocoa -framework WebKit

cp "$HERE/web/index.html" "$TARGET/web/"
cp "$HERE/web/dist/buddy.js" "$TARGET/web/dist/"
[ -f "$HERE/web/sprite.js" ] && cp "$HERE/web/sprite.js" "$TARGET/web/"
cp "$HERE/speak.py" "$HERE/trigger.sh" "$HERE/chatterbox_server.py" "$HERE/kokoro_characters.py" "$HERE/set_character.sh" "$TARGET/"
chmod +x "$TARGET/trigger.sh" "$TARGET/speak.py" "$TARGET/set_character.sh"
[ -f "$TARGET/config.json" ] || echo '{"fallback_say_voice": "Rishi"}' > "$TARGET/config.json"

mkdir -p "$HOME/.claude/hooks"
cp "$HERE/hook/permission-nag.sh" "$HOME/.claude/hooks/permission-nag.sh"
chmod +x "$HOME/.claude/hooks/permission-nag.sh"
python3 -I "$HERE/install_hooks.py"
echo "Installed. Test:  $TARGET/trigger.sh permission 'test'   then   $TARGET/trigger.sh clear"
