#!/usr/bin/env python3
"""Original cartoon character voices made with Kokoro's built-in Hindi voices.

    kokoro-venv/bin/python kokoro_characters.py OUT_DIR [character ...]   # sample lines
    kokoro-venv/bin/python kokoro_characters.py --cached CHARACTER KIND [TEXT]   # buddy alert:
        prints the path of the cached WAV for KIND (permission|reminder), making it first
        if needed. speak.py uses this when config.json has "engine": "kokoro".
    kokoro-venv/bin/python kokoro_characters.py --serve               # voice server on
        127.0.0.1:8767 that keeps the model loaded: POST /say {"name", "text"} returns
        {"path"} of a WAV of the character saying any English text (used for answers).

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


def has_devanagari(text):
    return any("\u0900" <= letter <= "\u097f" for letter in text)


def synthesize(pipeline, name, kind, out_path, text=None):
    import numpy
    import soundfile

    character = CHARACTERS[name]
    parts = [audio for _, _, audio in pipeline(text or character["lines"][kind], voice=character["voice"],
                                                speed=character["speed"])]
    raw_path = Path(str(out_path) + ".raw.wav")
    soundfile.write(raw_path, numpy.concatenate(parts), SAMPLE_RATE)
    temporary_path = Path(str(out_path) + ".part.wav")
    shape(raw_path, temporary_path, character["semitones"], character["eq"])
    raw_path.unlink()
    os.replace(temporary_path, out_path)


def cached_path(name, kind, text=None):
    """The file name carries a hash of everything that shapes the sound, so tuning a
    character or editing a line never plays a stale clip."""
    character = CHARACTERS[name]
    settings = {key: character[key] for key in ("voice", "speed", "semitones", "eq")}
    settings["lang"] = character.get("lang", "h")
    settings["line"] = text or character["lines"][kind]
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


SERVER_PORT = 8767
# Mishmish never talks: any answer comes out as cat noises (the subtitle shows the words).
CAT_NOISES = ["Meow?", "Mrrrp... meow!", "Meeeow!", "Mrrow? Meow meow!", "Purrr... meow.", "Hmm... meow!"]
_english_pipeline = []


def say_text(name, text):
    """Any English text in a character's voice (Kokoro's English reader, so the Hindi voices
    keep their desi accent). Returns the path of a fresh WAV."""
    import random
    import tempfile

    import numpy
    import soundfile
    from kokoro import KPipeline

    character = CHARACTERS.get(name, CHARACTERS["naughty_kid"])
    if name == "silent_cat":
        text = " ".join(random.sample(CAT_NOISES, 2))
    if not _english_pipeline:
        _english_pipeline.append(KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M"))
    parts = [audio for _, _, audio in _english_pipeline[0](text, voice=character["voice"],
                                                             speed=character["speed"])]
    out_directory = Path(tempfile.gettempdir()) / "permission-buddy-say"
    out_directory.mkdir(exist_ok=True)
    for old in sorted(out_directory.glob("*.wav"))[:-10]:
        old.unlink(missing_ok=True)          # keep only the last few answers
    stamp = hashlib.sha1(f"{name}{text}{os.getpid()}{random.random()}".encode()).hexdigest()[:10]
    raw_path = out_directory / f"{stamp}.raw.wav"
    out_path = out_directory / f"{stamp}.wav"
    soundfile.write(raw_path, numpy.concatenate(parts), SAMPLE_RATE)
    shape(raw_path, out_path, character["semitones"], character["eq"])
    raw_path.unlink()
    return out_path


def serve():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import threading

    lock = threading.Lock()                  # one synthesis at a time

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200 if self.path == "/health" else 404)
            self.end_headers()

        def do_POST(self):
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                with lock:
                    path = say_text(body.get("name", "naughty_kid"), str(body.get("text", ""))[:600])
                reply, status = {"path": str(path)}, 200
            except Exception as error:      # keep serving; the caller falls back to `say`
                reply, status = {"error": str(error)}, 500
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    say_text("naughty_kid", "Ready.")       # load the model before taking requests
    ThreadingHTTPServer(("127.0.0.1", SERVER_PORT), Handler).serve_forever()


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--serve":
        serve()
        return
    if len(sys.argv) in (4, 5) and sys.argv[1] == "--cached":
        # optional TEXT: your own line from the dashboard. English letters are read by
        # Kokoro's English reader in the character's voice; Devanagari by the Hindi one.
        name, kind = sys.argv[2], sys.argv[3]
        text = sys.argv[4].strip() if len(sys.argv) == 5 else ""
        if name not in CHARACTERS or kind not in CHARACTERS[name]["lines"]:
            sys.exit(f"unknown character or line: {name} {kind}")
        path = cached_path(name, kind, text or None)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            if text and not has_devanagari(text):
                from kokoro import KPipeline
                pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
            else:
                pipeline = pipeline_for(name)
            synthesize(pipeline, name, kind, path, text or None)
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
