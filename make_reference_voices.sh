#!/bin/bash
# Creates SYNTHETIC starter reference clips (macOS system voices, pitch-shifted) so
# Chatterbox has several distinct voices out of the box, without cloning anyone.
# Replace any clip with your own recording (or a consenting friend's) to customise it.
set -e
VOICES_DIRECTORY="$HOME/.claude/permission-buddy/voices"
mkdir -p "$VOICES_DIRECTORY"
SAMPLE_TEXT="Hey there! I am so happy to see you today. Let me tell you something really interesting, okay? We are going to figure this out together, one step at a time, and it is going to be awesome."

make_reference() {   # name  system-voice  pitch-factor  rate
  local name="$1" system_voice="$2" pitch_factor="$3" speaking_rate="$4"
  local raw_path="$VOICES_DIRECTORY/$name.raw.aiff"
  say -v "$system_voice" -r "$speaking_rate" -o "$raw_path" "$SAMPLE_TEXT"
  ffmpeg -loglevel error -y -i "$raw_path" \
    -af "asetrate=22050*$pitch_factor,aresample=24000,atempo=$(python3 -c "print(round(1/$pitch_factor,4))")" \
    -ac 1 -ar 24000 "$VOICES_DIRECTORY/$name.wav"
  rm -f "$raw_path"
  echo "  $name.wav  ($system_voice, pitch x$pitch_factor)"
}

echo "Generating starter reference clips in $VOICES_DIRECTORY"
make_reference buddy     Rishi   1.00 190
make_reference shinchan  Junior  1.45 200   # cheeky small-kid style
make_reference doraemon  Fred    1.15 170
make_reference nobita    Junior  1.25 165
make_reference samay     Rishi   0.88 160   # low, deadpan style
make_reference bassi     Rishi   1.05 185
make_reference didi      Lekha   1.00 175
make_reference sensei    Daniel  0.85 140

if [ ! -f "$VOICES_DIRECTORY/voices.json" ]; then
cat > "$VOICES_DIRECTORY/voices.json" <<'JSON'
{
  "buddy":    {"reference": "buddy.wav",    "exaggeration": 0.8, "cfg_weight": 0.35, "language": "en"},
  "shinchan": {"reference": "shinchan.wav", "exaggeration": 0.9, "cfg_weight": 0.3,  "language": "en", "pitch": 1.2},
  "doraemon": {"reference": "doraemon.wav", "exaggeration": 0.6, "cfg_weight": 0.45, "language": "en"},
  "nobita":   {"reference": "nobita.wav",   "exaggeration": 0.75,"cfg_weight": 0.4,  "language": "en", "pitch": 1.1},
  "samay":    {"reference": "samay.wav",    "exaggeration": 0.3, "cfg_weight": 0.5,  "language": "en"},
  "bassi":    {"reference": "bassi.wav",    "exaggeration": 0.7, "cfg_weight": 0.4,  "language": "hi"},
  "didi":     {"reference": "didi.wav",     "exaggeration": 0.8, "cfg_weight": 0.4,  "language": "hi"},
  "sensei":   {"reference": "sensei.wav",   "exaggeration": 0.25,"cfg_weight": 0.6,  "language": "en"},
  "naughty_kid": {"exaggeration": 1.4, "cfg_weight": 0.2, "language": "en", "pitch": 1.35}
}
JSON
fi
echo "Done. Edit voices.json to tune exaggeration (emotion), cfg_weight (pace) and pitch."
