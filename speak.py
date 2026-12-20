#!/usr/bin/env python3
"""Speaks the buddy's line.

Uses Kokoro when config.json has "engine": "kokoro" (character chosen by "buddy_voice",
see kokoro_characters.py), the local Chatterbox server when config.json has "engine": "chatterbox"
(voice chosen by "buddy_voice"), then ElevenLabs when ELEVENLABS_API_KEY (env or ~/.claude/permission-buddy/.env)
and a voice_id in config.json are set; otherwise falls back to macOS `say`.
usage: speak.py <permission|reminder> [message]
       speak.py --say CHARACTER TEXT   # any text (push-to-talk answers), via the Kokoro voice server
       speak.py --warm                 # start the Kokoro voice server so the next --say is quick
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

SUPPORT_DIRECTORY = os.path.expanduser("~/.claude/permission-buddy")

LINES = {
    "permission": "Oyeee! Hehehe... Approve karooo na, betaaa!",
    "reminder": "Oyeee betaaa! Abhi tak nahi kiya? Approve karooo!",
}


def read_config():
    try:
        with open(os.path.join(SUPPORT_DIRECTORY, "config.json")) as config_file:
            return json.load(config_file)
    except Exception:
        return {}


def read_api_key():
    key = os.environ.get("ELEVENLABS_API_KEY")
    if key:
        return key
    try:
        with open(os.path.join(SUPPORT_DIRECTORY, ".env")) as env_file:
            for line in env_file:
                if line.startswith("ELEVENLABS_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"')
    except Exception:
        pass
    return None


def speak_with_elevenlabs(text, voice_id, api_key):
    request = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
        data=json.dumps({
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.3, "similarity_boost": 0.75, "style": 0.8},
        }).encode(),
        headers={"xi-api-key": api_key, "content-type": "application/json", "accept": "audio/mpeg"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        audio_bytes = response.read()
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as audio_file:
        audio_file.write(audio_bytes)
        audio_path = audio_file.name
    subprocess.run(["afplay", audio_path])
    os.unlink(audio_path)


CHATTERBOX_URL = "http://127.0.0.1:8766"


def speak_with_chatterbox(text, voice_name):
    """Returns True if the local Chatterbox server took the line.
    Starts the server in the background if it is installed but not running
    (the first start loads the model, so that line falls back to `say`)."""
    try:
        request = urllib.request.Request(
            CHATTERBOX_URL + "/speak",
            data=json.dumps({"text": text, "voice": voice_name}).encode(),
            headers={"content-type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status == 200
    except Exception:
        venv_python = os.path.join(SUPPORT_DIRECTORY, "venv", "bin", "python")
        server_script = os.path.join(SUPPORT_DIRECTORY, "chatterbox_server.py")
        if os.path.exists(venv_python) and os.path.exists(server_script):
            log_path = os.path.join(SUPPORT_DIRECTORY, "chatterbox.log")
            subprocess.Popen(
                [venv_python, server_script],
                stdout=open(log_path, "a"), stderr=subprocess.STDOUT, start_new_session=True,
            )
        return False


def custom_line(config, character_name, kind):
    """Your own spoken line for this character from the dashboard, or "" for the default."""
    field = {"permission": "says", "reminder": "saysAgain"}.get(kind)
    script = (config.get("scripts") or {}).get(character_name) or {}
    return str(script.get(field) or "").strip() if field else ""


def speak_with_kokoro(character_name, kind, text=""):
    """Plays the character's cached Kokoro line, making it first if needed (a few
    seconds). Returns False if Kokoro isn't installed or fails."""
    venv_python = os.path.join(SUPPORT_DIRECTORY, "kokoro-venv", "bin", "python")
    script = os.path.join(SUPPORT_DIRECTORY, "kokoro_characters.py")
    if not (os.path.exists(venv_python) and os.path.exists(script)):
        return False
    try:
        result = subprocess.run([venv_python, "-I", script, "--cached", character_name, kind]
                                + ([text] if text else []),
                                capture_output=True, text=True, timeout=120)
    except Exception:
        return False
    lines = result.stdout.strip().splitlines()
    if result.returncode != 0 or not lines or not os.path.exists(lines[-1]):
        return False
    subprocess.run(["afplay", lines[-1]])
    return True


CACHE_DIRECTORY = os.path.join(SUPPORT_DIRECTORY, "voices", "cache")


def cached_line_path(voice_name, kind):
    # The text's hash is in the name, so editing a line never plays a stale clip.
    text_hash = hashlib.sha1(LINES[kind].encode()).hexdigest()[:8]
    return os.path.join(CACHE_DIRECTORY, f"{voice_name}_{kind}_{text_hash}.wav")


def generate_cached_line(voice_name, kind):
    """Asks Chatterbox for the line and stores it, so later alerts play instantly.
    Generation is slow on this machine (minutes), so callers run this detached."""
    os.makedirs(CACHE_DIRECTORY, exist_ok=True)
    request = urllib.request.Request(
        CHATTERBOX_URL + "/tts",
        data=json.dumps({"text": LINES[kind], "voice": voice_name, "language": "en"}).encode(),
        headers={"content-type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=900) as response:
        audio_bytes = response.read()
    temporary_path = cached_line_path(voice_name, kind) + ".part"
    with open(temporary_path, "wb") as audio_file:
        audio_file.write(audio_bytes)
    os.replace(temporary_path, cached_line_path(voice_name, kind))


KOKORO_SERVER_URL = "http://127.0.0.1:8767"


def kokoro_server_is_up():
    try:
        with urllib.request.urlopen(KOKORO_SERVER_URL + "/health", timeout=1):
            return True
    except Exception:
        return False


def start_kokoro_server():
    """Starts kokoro_characters.py --serve in the background unless it's already up."""
    venv_python = os.path.join(SUPPORT_DIRECTORY, "kokoro-venv", "bin", "python")
    script = os.path.join(SUPPORT_DIRECTORY, "kokoro_characters.py")
    if kokoro_server_is_up() or not os.path.exists(venv_python):
        return
    lock_path = os.path.join(tempfile.gettempdir(), "permission-buddy-kokoro.lock")
    try:   # one starter at a time (the model takes ~10s to load)
        if time.time() - os.path.getmtime(lock_path) < 60:
            return
    except OSError:
        pass
    open(lock_path, "w").close()
    subprocess.Popen([venv_python, "-I", script, "--serve"], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def say_any_text(character_name, text):
    """Speaks TEXT as the character; falls back to macOS `say` if Kokoro isn't available."""
    config = read_config()
    if config.get("engine") == "kokoro":
        start_kokoro_server()
        deadline = time.time() + 45
        while not kokoro_server_is_up() and time.time() < deadline:
            time.sleep(0.5)
        try:
            request = urllib.request.Request(
                KOKORO_SERVER_URL + "/say", headers={"Content-Type": "application/json"},
                data=json.dumps({"name": character_name, "text": text}).encode())
            with urllib.request.urlopen(request, timeout=60) as response:
                path = json.load(response).get("path")
            if path and os.path.exists(path):
                subprocess.run(["afplay", path])
                return
        except Exception:
            pass
    subprocess.run(["say", "-v", config.get("fallback_say_voice", "Rishi"), "-r", "175", text])


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--say":
        say_any_text(sys.argv[2], sys.argv[3])
        return
    if len(sys.argv) == 4 and sys.argv[1] == "--line":
        # the dashboard's "Hear" button: CHARACTER KIND with your current script
        character_name, kind = sys.argv[2], sys.argv[3]
        config = read_config()
        line = custom_line(config, character_name, kind)
        if not speak_with_kokoro(character_name, kind, line):
            subprocess.run(["say", "-v", config.get("fallback_say_voice", "Rishi"), "-r", "165",
                            line or LINES.get(kind, LINES["permission"])])
        return
    if len(sys.argv) == 2 and sys.argv[1] == "--warm":
        if read_config().get("engine") == "kokoro":
            start_kokoro_server()
        return
    if len(sys.argv) == 4 and sys.argv[1] == "--cache":
        generate_cached_line(sys.argv[2], sys.argv[3])
        return
    kind = sys.argv[1] if len(sys.argv) > 1 else "permission"
    if kind not in LINES:
        kind = "permission"
    text = LINES.get(kind, LINES["permission"])
    config = read_config()
    api_key = read_api_key()
    voice_id = config.get("voice_id")
    character_name = config.get("buddy_voice", "naughty_kid")
    line = custom_line(config, character_name, kind)
    if line:
        text = line
    if config.get("engine") == "kokoro":
        if speak_with_kokoro(character_name, kind, line):
            return
    if config.get("engine") == "chatterbox":
        voice_name = config.get("buddy_voice", "shinchan")
        cached_path = cached_line_path(voice_name, kind)
        if os.path.exists(cached_path):
            subprocess.run(["afplay", cached_path])
            return
        # Not cached yet: build it in the background (also starts the server if needed)
        # and use the offline voice this time.
        speak_with_chatterbox_is_available = False
        try:
            with urllib.request.urlopen(CHATTERBOX_URL + "/health", timeout=2):
                speak_with_chatterbox_is_available = True
        except Exception:
            speak_with_chatterbox("", voice_name)  # starts the server
        if speak_with_chatterbox_is_available:
            subprocess.Popen(
                [sys.executable, os.path.abspath(__file__), "--cache", voice_name, kind],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
            )
    if api_key and voice_id:
        try:
            speak_with_elevenlabs(text, voice_id, api_key)
            return
        except Exception:
            pass  # fall through to the offline voice
    # Offline fallback. Rishi is an Indian-English system voice.
    subprocess.run(["say", "-v", config.get("fallback_say_voice", "Rishi"), "-r", "165", text])


main()
