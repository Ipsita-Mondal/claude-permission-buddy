#!/usr/bin/env python3
"""Local multi-voice TTS server built on Chatterbox (MIT, resemble-ai/chatterbox).

Keeps the model loaded so each line is fast. Voices are defined in
~/.claude/permission-buddy/voices/voices.json; each points at a short reference
clip (5-15 s of clean speech) that Chatterbox matches.

Only use reference clips you have the right to use: your own voice, someone who
agreed to it, or the synthetic starter clips from make_reference_voices.sh.

Routes (127.0.0.1:8766 only):
  POST /speak  {"text": "...", "voice": "shinchan", "language": "en"}  -> plays it, returns 200
  POST /tts    same body                                            -> returns audio/wav bytes
  GET  /voices                                                      -> voices.json contents
"""
import io
import json
import os
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import torch
import torchaudio

SUPPORT_DIRECTORY = os.path.expanduser("~/.claude/permission-buddy")
VOICES_DIRECTORY = os.path.join(SUPPORT_DIRECTORY, "voices")
VOICES_FILE = os.path.join(VOICES_DIRECTORY, "voices.json")
PORT = 8766

device_name = "mps" if torch.backends.mps.is_available() else "cpu"
generation_lock = threading.Lock()   # one generation at a time
playback_lock = threading.Lock()
english_model = None
multilingual_model = None


def load_voices():
    with open(VOICES_FILE) as voices_file:
        return json.load(voices_file)


def get_english_model():
    global english_model
    if english_model is None:
        from chatterbox.tts import ChatterboxTTS
        english_model = ChatterboxTTS.from_pretrained(device=device_name)
    return english_model


def get_multilingual_model():
    # Separate model, only loaded the first time a non-English line is requested.
    global multilingual_model
    if multilingual_model is None:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        multilingual_model = ChatterboxMultilingualTTS.from_pretrained(device=device_name)
    return multilingual_model


def synthesize_wav_bytes(text, voice_name, language_code):
    voices = load_voices()
    voice_settings = voices.get(voice_name) or voices.get("buddy") or {}
    reference_path = voice_settings.get("reference")
    if reference_path and not os.path.isabs(reference_path):
        reference_path = os.path.join(VOICES_DIRECTORY, reference_path)
    if reference_path and not os.path.exists(reference_path):
        reference_path = None
    language_code = language_code or voice_settings.get("language", "en")
    generation_options = {
        "exaggeration": float(voice_settings.get("exaggeration", 0.5)),
        "cfg_weight": float(voice_settings.get("cfg_weight", 0.5)),
    }
    if reference_path:
        generation_options["audio_prompt_path"] = reference_path

    with generation_lock:
        if language_code == "en":
            model = get_english_model()
            waveform = model.generate(text, **generation_options)
        else:
            model = get_multilingual_model()
            waveform = model.generate(text, language_id=language_code, **generation_options)
        sample_rate = model.sr

    # Optional pitch shift per voice (e.g. a higher, kid-like voice), applied after synthesis.
    pitch_factor = float(voice_settings.get("pitch", 1.0))
    wav_buffer = io.BytesIO()
    torchaudio.save(wav_buffer, waveform.cpu(), sample_rate, format="wav")
    wav_bytes = wav_buffer.getvalue()
    if abs(pitch_factor - 1.0) > 0.01:
        wav_bytes = shift_pitch(wav_bytes, sample_rate, pitch_factor)
    return wav_bytes


def shift_pitch(wav_bytes, sample_rate, pitch_factor):
    shifted = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-af",
         f"asetrate={sample_rate}*{pitch_factor},aresample={sample_rate},atempo={1 / pitch_factor:.4f}",
         "-f", "wav", "pipe:1"],
        input=wav_bytes, capture_output=True,
    )
    return shifted.stdout if shifted.returncode == 0 and shifted.stdout else wav_bytes


def play_wav_bytes(wav_bytes):
    with playback_lock:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as audio_file:
            audio_file.write(wav_bytes)
            audio_path = audio_file.name
        subprocess.run(["afplay", audio_path])
        os.unlink(audio_path)


class TTSRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, *arguments):
        pass

    def _read_json_body(self):
        body_length = int(self.headers.get("content-length", 0))
        return json.loads(self.rfile.read(body_length) or b"{}")

    def do_GET(self):
        if self.path == "/voices":
            payload = json.dumps(load_voices()).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(payload)
        elif self.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        try:
            request_body = self._read_json_body()
            text = str(request_body.get("text", "")).strip()[:1000]
            if not text:
                raise ValueError("empty text")
            wav_bytes = synthesize_wav_bytes(
                text, request_body.get("voice", "buddy"), request_body.get("language")
            )
        except Exception as error:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(str(error).encode())
            return

        if self.path == "/speak":
            threading.Thread(target=play_wav_bytes, args=(wav_bytes,), daemon=True).start()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"playing")
        elif self.path == "/tts":
            self.send_response(200)
            self.send_header("content-type", "audio/wav")
            self.send_header("content-length", str(len(wav_bytes)))
            self.end_headers()
            self.wfile.write(wav_bytes)
        else:
            self.send_response(404)
            self.end_headers()


if __name__ == "__main__":
    print(f"loading Chatterbox on {device_name} ...", flush=True)
    get_english_model()
    print(f"ready on http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), TTSRequestHandler).serve_forever()
