#!/usr/bin/env python3
"""Original cartoon character voices made with Kokoro's built-in Hindi voices.

    kokoro-venv/bin/python kokoro_characters.py OUT_DIR [character ...]   # sample lines
    kokoro-venv/bin/python kokoro_characters.py --cached CHARACTER KIND   # buddy alert:
        prints the path of the cached WAV for KIND (permission|reminder), making it first
        if needed. speak.py uses this when config.json has "engine": "kokoro".

No voice here is cloned from anyone: each character is a Kokoro voice (or a blend of
two) shaped with pitch, speed and EQ, plus lines written for that personality.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SAMPLE_RATE = 24000
CACHE_DIRECTORY = os.path.expanduser("~/.claude/permission-buddy/voices/kokoro-cache")

CHARACTERS = {
    # bratty 5-year-old: very high, quick, teasing, giggly. English words written in
    # Devanagari, so the Hindi voices read them with a desi accent.
    "naughty_kid": {
        "voice": "hf_alpha,hf_beta", "speed": 1.12, "semitones": 7,
        "eq": "equalizer=f=3200:t=q:w=1:g=5",              # bright and cheeky
        "lines": {
            "sample": "ओयेए! अप्रूव इट... ऑर यू हैव टू बाय मी स्नैक्स! हेहेहे!",
            "permission": "ओयेए! अप्रूव इट... ऑर यू हैव टू बाय मी स्नैक्स! हेहेहे!",
            "reminder": "ओयेए! स्टिल वेटिंग? अप्रूव इट नाउ... ऑर इट्स डबल स्नैक्स! हीहीही!",
        },
    },
    # the same kid with Kokoro's American English voice
    "naughty_kid_en": {
        "lang": "a", "voice": "af_heart,af_bella", "speed": 1.1, "semitones": 6,
        "eq": "equalizer=f=3200:t=q:w=1:g=5",
        "lines": {
            "sample": "Oyeee! Approve it... or you have to buy me snacks! Hehehe!",
            "permission": "Oyeee! Approve it... or you have to buy me snacks! Hehehe!",
            "reminder": "Oyeee! Still waiting? Approve it now... or it's double snacks! Hee hee hee!",
        },
    },
    # round, warm, caring robot-cat friend: slightly nasal, slower, clear
    "gadget_cat": {
        "voice": "hf_beta", "speed": 0.95, "semitones": 3,
        "eq": "equalizer=f=1100:t=q:w=1.2:g=6,equalizer=f=200:t=q:w=1:g=3",  # nasal + round
        # English, written in Devanagari so the Hindi voices say it with a desi accent
        "lines": {
            "sample": "हे बडी! आई विल थ्रो अ गैजेट... इफ़ यू वोंट अप्रूव!",
            "permission": "हे बडी! आई विल थ्रो अ गैजेट... इफ़ यू वोंट अप्रूव!",
            "reminder": "स्टिल नॉट अप्रूव्ड? ओके... हियर कम्स द गैजेट!",
        },
    },
    # soft, whiny, lazy schoolboy: long vowels, complaining
    "lazy_boy": {
        "voice": "hf_alpha", "speed": 0.9, "semitones": 2,
        "eq": "equalizer=f=4000:t=q:w=1:g=-3",              # softer, duller
        "lines": {
            "sample": "उफ़्फ़्फ़... फिर से परमिशन? मुझसे नहीं होगा... अच्छा... ठीक है, करता हूँ।",
            "permission": "उफ़्फ़्फ़... क्लॉड फिर से परमिशन माँग रहा है... अप्रूव कर दो ना यार...",
            "reminder": "मुझसे नहीं होगा... तुम ही अप्रूव कर दो... प्लीज़...",
        },
    },
    # silent cat: sounds only, no real dialogue
    "silent_cat": {
        "voice": "hf_beta", "speed": 1.15, "semitones": 8,
        "eq": "equalizer=f=2500:t=q:w=1:g=4",
        "lines": {
            "sample": "म्याऊँ? ... आह! ... गुल्प... म्याऊँऊँऊँ!",
            "permission": "म्याऊँ? ... आह! ... म्याऊँऊँऊँ!",
            "reminder": "हम्म्म... गुल्प... म्याऊँ!",
        },
    },
}


def shape(raw_path, out_path, semitones, eq):
    """Raise the pitch without changing the speed, then apply the character's EQ."""
    factor = 2 ** (semitones / 12)
    filters = f"asetrate={SAMPLE_RATE}*{factor:.4f},aresample={SAMPLE_RATE},atempo={1 / factor:.4f}"
    if eq:
        filters += "," + eq
    filters += ",alimiter=limit=0.95"
    # The overlay app may run without Homebrew on its PATH.
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-i", str(raw_path), "-af", filters,
                    str(out_path)], check=True)


def synthesize(pipeline, name, kind, out_path):
    import numpy
    import soundfile

    character = CHARACTERS[name]
    parts = [audio for _, _, audio in pipeline(character["lines"][kind], voice=character["voice"],
                                                speed=character["speed"])]
    raw_path = Path(str(out_path) + ".raw.wav")
    soundfile.write(raw_path, numpy.concatenate(parts), SAMPLE_RATE)
    temporary_path = Path(str(out_path) + ".part.wav")
    shape(raw_path, temporary_path, character["semitones"], character["eq"])
    raw_path.unlink()
    os.replace(temporary_path, out_path)


def cached_path(name, kind):
    """The file name carries a hash of everything that shapes the sound, so tuning a
    character or editing a line never plays a stale clip."""
    character = CHARACTERS[name]
    settings = {key: character[key] for key in ("voice", "speed", "semitones", "eq")}
    settings["lang"] = character.get("lang", "h")
    settings["line"] = character["lines"][kind]
    digest = hashlib.sha1(json.dumps(settings, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8]
    return Path(CACHE_DIRECTORY) / f"{name}_{kind}_{digest}.wav"


_pipelines = {}


def pipeline_for(name):
    """One Kokoro pipeline per language ("h" Hindi by default, "a" American English)."""
    # Imported here so a cache hit (every alert after the first) skips loading the model.
    from kokoro import KPipeline

    lang = CHARACTERS[name].get("lang", "h")
    if lang not in _pipelines:
        _pipelines[lang] = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")
    return _pipelines[lang]


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--cached":
        name, kind = sys.argv[2], sys.argv[3]
        if name not in CHARACTERS or kind not in CHARACTERS[name]["lines"]:
            sys.exit(f"unknown character or line: {name} {kind}")
        path = cached_path(name, kind)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            synthesize(pipeline_for(name), name, kind, path)
        print(path)
        return
    out_dir = Path(sys.argv[1])
    names = sys.argv[2:] or list(CHARACTERS)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in names:
        synthesize(pipeline_for(name), name, "sample", out_dir / f"{name}.wav")
        print("done", name)


if __name__ == "__main__":
    main()
