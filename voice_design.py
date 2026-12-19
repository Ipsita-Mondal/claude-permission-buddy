#!/usr/bin/env python3
"""Creates ORIGINAL character voices with ElevenLabs Voice Design.

Each voice is generated from a text description (no real person's or actor's
voice is cloned or imitated by name). Voices sound like the described archetype,
not like any specific individual.

usage:
  export ELEVENLABS_API_KEY=...        # or put it in ~/.claude/permission-buddy/.env
  python3 voice_design.py --dry-run     # show what would be generated, no API calls
  python3 voice_design.py               # generate previews only (saved in ./previews)
  python3 voice_design.py --save        # also save voices to your account and
                                        # write the IDs into VoicePersona.swift + buddy config
  python3 voice_design.py --save --only shinchan buddy
"""
import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request

API_BASE = "https://api.elevenlabs.io/v1"
SUPPORT_DIRECTORY = os.path.expanduser("~/.claude/permission-buddy")
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SWIFT_PATH = os.path.join(HERE, "..", "repos", "clicky", "leanring-buddy", "VoicePersona.swift")

# Preview text must be 100-1000 characters.
VOICES = [
    {
        "id": "buddy", "name": "Bro-bot (permission buddy)",
        "description": "Hyper, friendly young Indian-English male, big goofy energy, stretches words out like 'heyyyy broooo', playful and loud, like a best friend barging in.",
        "text": "Heyyyy broooo! Wake up, wake up! Claude has been waiting for you for ages and you totally forgot, didn't you? Come on, come on, go and click allow, bro!",
    },
    {
        "id": "shinchan", "name": "Cheeky kid persona",
        "description": "Mischievous, hyperactive five year old boy, nasal and squeaky, shameless giggly attitude, teasing sing-song delivery, very expressive.",
        "text": "Ohooo, look at this, you have so many tabs open! Hehe, you are so silly. Come on, I will teach you the answer, but first give me a snack, okay? Hehehe!",
    },
    {
        "id": "doraemon", "name": "Gadget robot cat persona",
        "description": "Warm, slightly raspy, fussy but kind cartoon robot character, middle aged, a little worried and encouraging, friendly teacher tone.",
        "text": "Don't worry, don't worry. Everything has a solution. Here, take this little gadget from my pocket and we will fix it together, one step at a time, okay?",
    },
    {
        "id": "nobita", "name": "Sleepy schoolboy persona",
        "description": "Soft, whiny, lovable ten year old boy, slightly sleepy and lazy, panics dramatically and then gets hopeful, very emotional delivery.",
        "text": "Ahh, I forgot to do my homework again! What do I do, what do I do? Please help me, I promise I will study properly this time. Okay, maybe tomorrow, though.",
    },
    {
        "id": "samay", "name": "Dry deadpan comedian persona",
        "description": "Dry, flat, deadpan Indian male in his thirties, unbothered, calm and slightly sarcastic, Hinglish delivery, long pauses, understated roasting.",
        "text": "Wow. Fourteen tabs open and you are still asking me what to do. Bahut accha. Ek kaam karo, close twelve of them. Then we talk. Chalo, ab dekhte hain kya hota hai.",
    },
    {
        "id": "bassi", "name": "Storyteller comedian persona",
        "description": "Animated, chatty Indian male storyteller in his thirties, warm and relatable, Hindi and Hinglish, expressive pauses, slightly dramatic about everyday middle class life.",
        "text": "Arre bhai, suno na, ek baar hostel mein aisa hua tha. Sab log exam ke ek raat pehle padhai kar rahe the. Aur main? Main bhi kar raha tha, bas notes ka photo le raha tha!",
    },
    {
        "id": "didi", "name": "Bollywood elder sister persona",
        "description": "Dramatic, affectionate Indian woman in her forties, filmy dialogue delivery, big emotions, warm and teasing, uses 'beta' and 'arre'.",
        "text": "Arre beta, itni der se kya kar rahe ho? Meri jaan, yeh problem toh bahut chhoti hai. Ruko, didi ko bataane do, ek minute mein sab theek ho jayega, dekhna tum!",
    },
    {
        "id": "sensei", "name": "Calm sensei persona",
        "description": "Calm, slow, wise elderly male teacher, soft and steady voice, gentle pauses, reassuring and unhurried, like a mountain monk.",
        "text": "Breathe in slowly. A problem is only a question that has not yet found its answer. Look at it gently, and the next step will appear, as quietly as morning light.",
    },
]


def read_api_key():
    key = os.environ.get("ELEVENLABS_API_KEY")
    if key:
        return key
    try:
        with open(os.path.join(SUPPORT_DIRECTORY, ".env")) as env_file:
            for line in env_file:
                if line.startswith("ELEVENLABS_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return None


def api_post(path, payload, api_key):
    request = urllib.request.Request(
        API_BASE + path,
        data=json.dumps(payload).encode(),
        headers={"xi-api-key": api_key, "content-type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def design_preview(voice, api_key):
    payload = {"voice_description": voice["description"], "text": voice["text"]}
    try:
        return api_post("/text-to-voice/design", payload, api_key)
    except urllib.error.HTTPError as error:
        if error.code not in (404, 405):
            raise
        # Older API shape
        return api_post("/text-to-voice/create-previews", payload, api_key)


def save_voice(voice, generated_voice_id, api_key):
    result = api_post("/text-to-voice", {
        "voice_name": voice["name"],
        "voice_description": voice["description"],
        "generated_voice_id": generated_voice_id,
    }, api_key)
    return result["voice_id"]


def patch_swift_file(swift_path, persona_id, voice_id):
    with open(swift_path) as swift_file:
        source = swift_file.read()
    pattern = re.compile(r'(id: "%s".*?voiceID: ")[A-Za-z0-9]+(")' % re.escape(persona_id), re.S)
    patched, count = pattern.subn(r"\g<1>%s\g<2>" % voice_id, source, count=1)
    if count:
        with open(swift_path, "w") as swift_file:
            swift_file.write(patched)
    return bool(count)


def write_buddy_config(voice_id):
    os.makedirs(SUPPORT_DIRECTORY, exist_ok=True)
    config_path = os.path.join(SUPPORT_DIRECTORY, "config.json")
    try:
        with open(config_path) as config_file:
            config = json.load(config_file)
    except Exception:
        config = {}
    config["voice_id"] = voice_id
    with open(config_path, "w") as config_file:
        json.dump(config, config_file, indent=2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--save", action="store_true", help="save voices to your ElevenLabs account")
    parser.add_argument("--only", nargs="*", help="persona ids to generate")
    parser.add_argument("--buddy-voice", default="shinchan", help="which designed voice the buddy speaks with")
    parser.add_argument("--swift", default=DEFAULT_SWIFT_PATH, help="path to VoicePersona.swift")
    arguments = parser.parse_args()

    selected_voices = [v for v in VOICES if not arguments.only or v["id"] in arguments.only]
    if arguments.dry_run:
        for voice in selected_voices:
            print(f"[{voice['id']}] {voice['name']}\n  {voice['description']}\n")
        print("Dry run only: no API calls made.")
        return

    api_key = read_api_key()
    if not api_key:
        sys.exit("Set ELEVENLABS_API_KEY (env var or ~/.claude/permission-buddy/.env) first.")

    os.makedirs(os.path.join(HERE, "previews"), exist_ok=True)
    generated_ids = {}
    for voice in selected_voices:
        print(f"designing {voice['id']} ...")
        result = design_preview(voice, api_key)
        preview = result["previews"][0]
        preview_path = os.path.join(HERE, "previews", f"{voice['id']}.mp3")
        with open(preview_path, "wb") as audio_file:
            audio_file.write(base64.b64decode(preview["audio_base_64"]))
        print(f"  preview saved: {preview_path}")

        if arguments.save:
            voice_id = save_voice(voice, preview["generated_voice_id"], api_key)
            generated_ids[voice["id"]] = voice_id
            if voice["id"] == arguments.buddy_voice:
                write_buddy_config(voice_id)
            if voice["id"] != "buddy" and os.path.exists(arguments.swift):
                patch_swift_file(arguments.swift, voice["id"], voice_id)
            print(f"  saved voice_id={voice_id}")

    if generated_ids:
        with open(os.path.join(HERE, "voices.generated.json"), "w") as output_file:
            json.dump(generated_ids, output_file, indent=2)
        print("Done. IDs written to voices.generated.json (and VoicePersona.swift / buddy config).")
    else:
        print("Listen to ./previews, then re-run with --save to keep the ones you like.")


main()
