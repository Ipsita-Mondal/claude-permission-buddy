#!/bin/bash
# Picks the buddy character and its matching Kokoro voice (the menu bar picker does the same).
# Usage: set_character.sh <naughty_kid|gadget_cat|silent_cat>
set -e
CHARACTER="${1:-}"
case "$CHARACTER" in
  naughty_kid|gadget_cat|silent_cat) ;;
  *) echo "usage: $0 <naughty_kid|gadget_cat|silent_cat>" >&2; exit 1 ;;
esac
TARGET="$HOME/.claude/permission-buddy"
printf 'window.BUDDY_CHARACTER = "%s";\n' "$CHARACTER" > "$TARGET/web/character.js"
python3 -I - "$TARGET/config.json" "$CHARACTER" <<'PY'
import json, sys
path, character = sys.argv[1:3]
try: config = json.load(open(path))
except Exception: config = {}
config["buddy_voice"] = character
json.dump(config, open(path, "w"), indent=2)
PY
# a running buddy notices the new character.js and reloads by itself
echo "Buddy is now $CHARACTER. Try: $TARGET/trigger.sh permission test"
