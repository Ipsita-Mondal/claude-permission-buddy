#!/bin/bash
# Installs Kokoro (Apache-2.0, 82M parameters, fast on Apple silicon) into its own venv
# and switches the buddy to it. Download: PyTorch + Kokoro (~1 GB) now, ~330 MB of
# model weights from Hugging Face on first use. Hindi needs espeak-ng.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
TARGET="$HOME/.claude/permission-buddy"
command -v espeak-ng >/dev/null || brew install espeak-ng
/opt/homebrew/bin/python3.11 -m venv "$TARGET/kokoro-venv"
"$TARGET/kokoro-venv/bin/pip" install --upgrade pip
"$TARGET/kokoro-venv/bin/pip" install "kokoro>=0.9" soundfile
# Optional spaCy plugin that breaks on new PyTorch (torch.jit.script); English doesn't need it.
"$TARGET/kokoro-venv/bin/pip" uninstall -y spacy-curated-transformers curated-transformers curated-tokenizers || true
cp "$HERE/kokoro_characters.py" "$HERE/speak.py" "$TARGET/"
python3 -I - "$TARGET/config.json" <<'PY'
import json, sys
path = sys.argv[1]
try: config = json.load(open(path))
except Exception: config = {}
config.update({"engine": "kokoro", "buddy_voice": "naughty_kid"})
json.dump(config, open(path, "w"), indent=2)
PY
echo "Installed. Characters: naughty_kid, gadget_cat, lazy_boy, silent_cat (\"buddy_voice\" in $TARGET/config.json)."
