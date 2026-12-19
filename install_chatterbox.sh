#!/bin/bash
# Installs Chatterbox (MIT) into its own venv and copies the server.
# Download: PyTorch + Chatterbox packages (~2 GB) now, model weights from
# Hugging Face (~3 GB English, ~3 GB more for multilingual) on first use.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
TARGET="$HOME/.claude/permission-buddy"
/opt/homebrew/bin/python3.11 -m venv "$TARGET/venv"
"$TARGET/venv/bin/pip" install --upgrade pip
"$TARGET/venv/bin/pip" install chatterbox-tts
cp "$HERE/chatterbox_server.py" "$TARGET/"
python3 -I - "$TARGET/config.json" <<'PY'
import json, sys
path = sys.argv[1]
try: config = json.load(open(path))
except Exception: config = {}
config.update({"engine": "chatterbox", "buddy_voice": config.get("buddy_voice", "shinchan")})
json.dump(config, open(path, "w"), indent=2)
PY
echo "Installed. Start the server once to download the model:"
echo "  $TARGET/venv/bin/python $TARGET/chatterbox_server.py"
