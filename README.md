# Claude Permission Buddy

A little character that **runs across your Mac screen and shouts "Oyeee! Approve it... or you have to buy me snacks!"** when Claude Code is waiting for you to approve a permission, so you stop leaving it hanging.

- Wakes up only when Claude Code asks for permission (or has been idle), runs corner to corner, and goes back to sleep when you answer.
- Re-nags every 40 seconds (up to 8 times) until you respond, plus a normal macOS notification.
- Click-through overlay on whichever display your mouse is on. It never blocks your clicks.
- Eight swappable **original** voices, generated locally with [Chatterbox](https://github.com/resemble-ai/chatterbox) (MIT) or designed with ElevenLabs Voice Design.
- Bonus: a patch that adds switchable voice personas and multilingual replies to [Clicky](https://github.com/farzaa/clicky).

macOS only (Apple silicon tested). Built with a Swift overlay, three.js and Python.

## Quick start

```bash
git clone https://github.com/Ipsita-Mondal/claude-permission-buddy.git
cd claude-permission-buddy
./install.sh
```

`install.sh` bundles the 3D scene, compiles the overlay, installs everything to `~/.claude/permission-buddy/`, and adds the hooks to `~/.claude/settings.json` (it backs that file up first to `settings.json.bak-permission-buddy`). Restart your Claude Code sessions afterwards so the hooks load.

Try it:

```bash
~/.claude/permission-buddy/trigger.sh permission "test"   # wake the buddy
~/.claude/permission-buddy/trigger.sh clear               # send it back to sleep
```

Requirements: macOS 13+, Xcode command line tools (`swiftc`), Node.js, Python 3.

## What it does

- **Allow / Deny card.** When Claude Code asks for permission, the buddy runs to the bottom-right corner and stands next to a card showing where it comes from (the app Claude Code runs in, the folder and the git branch, with a **Show** button that brings that window to the front), the tool and the exact command or file, with **Allow** and **Deny** buttons that answer Claude Code directly (a `PermissionRequest` hook, `hook/permission-request.py`). Clicking never steals focus from your terminal. Nobody clicks within 90 seconds (`"card_wait_seconds"` in `config.json`), or you click *answer in the terminal instead*, and the question goes back to the normal terminal prompt. Set `"card": false` in `config.json` to turn the card off. Sessions that were already open when you installed need a restart to pick up the card's hook.
- **Subtitles.** A caption bar at the bottom of the screen shows who is talking and what they said.
- **Buddy dashboard.** The face in the menu bar opens a dashboard: pick your buddy and write its script (the speech bubble, what it says out loud, the nag, and the reactions to Allow and Deny), hear each line in its voice, and set the size, the card and how long it waits. Changes show at once, no restart. Your scripts are saved in `~/.claude/permission-buddy/config.json`, not in the repo.
- **Push-to-talk.** Press **Control-Shift-A** (or *Ask buddy* in the menu bar), ask a question out loud, and your buddy answers in character, in its own voice. Speech is recognised on your Mac by macOS (English, India); the answer comes from your own Claude Code login (`claude -p` with Haiku, no tools, no hooks, nothing saved). The first time, macOS asks to allow the microphone and speech recognition for PermissionBuddy.

## How it works

```
Claude Code PermissionRequest hook ──► hook/permission-request.py ──► requests/<id>.json
Claude Code Notification hook ──────► hook/permission-nag.sh          (waits for answers/<id>.json)
                                     │  macOS notification
                                     │  trigger.sh ──► trigger.json
                                     ▼
                           PermissionBuddy.app (Swift overlay + WKWebView + three.js, menu bar icon)
                                     │  wakes the character, shows the card, writes your click
                                     ▼
                                 speak.py ──► voice

Control-Shift-A ──► macOS speech recognition ──► ask.py (claude -p) ──► speak.py --say ──► Kokoro voice server
```

| Piece | File |
|---|---|
| Overlay window, menu bar, picker window, push-to-talk; watches the trigger file and follows your mouse to the right display | `BuddyApp.swift` (bundled as `PermissionBuddy.app` with `app/Info.plist`) |
| 3D scene, animation, speech bubble, card, subtitles | `web/main.js`, `web/index.html` |
| Picker window | `web/picker.html` |
| Shows the Allow/Deny card and answers Claude Code | `hook/permission-request.py` |
| Hook that fires on permission prompts, re-nags, clears | `hook/permission-nag.sh` |
| Answers spoken questions in character | `ask.py` |
| Picks the voice engine and plays the line | `speak.py` |
| Local multi-voice text-to-speech server | `chatterbox_server.py` |

Pick one of three original characters, all modelled in Blender:

| Character | Who | Bubble |
|---|---|---|
| `naughty_kid` (default) | **Chotu**, a cheeky kid in a backwards cap | "oyeee! approve it or buy me snacks!" |
| `gadget_cat` | **Tinku**, a mint robot cat with a control panel, tool belt and light-bulb tail; throws a gadget at each corner | "hey buddy! approve... or I throw a gadget!" |
| `silent_cat` | **Mishmish**, a skinny, nervous lavender cat who only meows | "MEOW?!! (approve!!)" |

```bash
~/.claude/permission-buddy/set_character.sh gadget_cat   # also switches to that character's Kokoro voice
```

Bro-bot, the original blue robot, is the fallback if a model can't load.

### Rebuild the characters in Blender (optional)

`blender/naughty_kid.py`, `gadget_cat.py` and `silent_cat.py` build the characters from script (shared helpers in `blender/cartoon_parts.py`) and export `web/models/<name>.glb`. Each part's origin is its joint, and its name (`Body`, `Arm_L`, `Leg_R`, `Eye_L`, `Mouth`...) tells `web/main.js` which animated pivot drives it.

```bash
brew install --cask blender
blender --background --factory-startup --python blender/naughty_kid.py -- \
  --out web/models/naughty_kid.glb --preview previews/
./install.sh
```

`--preview` also saves front, three-quarter and side renders to check the model. Made with the [blender-web-3d](https://github.com/czlonkowski/blender-web-3d-skill) Claude Code skill.

### Use your own character picture (optional, personal use)

If `web/sprite.js` exists, the buddy shows that picture instead of its 3D model, hopping along the bottom of the screen. `window.BUDDY_SPRITE` applies to every buddy; `window.BUDDY_SPRITES = {"gadget_cat": "data:..."}` gives a picture to one buddy only. Create it from any PNG you have the right to use:

```bash
python3 - <<'PY'
import base64
data = base64.b64encode(open("my-character.png", "rb").read()).decode()
open("web/sprite.js", "w").write('window.BUDDY_SPRITE="data:image/png;base64,%s";\n' % data)
PY
./install.sh
```

A white background is removed automatically. This repo deliberately does **not** include any copyrighted character artwork. If you use a picture of a copyrighted character, keep it on your own machine.

### Animate your own clips (optional, personal use)

A short video of a character on a white background (a screen recording of a GIF works) can become a looping animation: `run` plays while the buddy runs, `ask` while it pops up, waves and waits by the card.

```bash
~/.claude/permission-buddy/kokoro-venv/bin/python tools/make_animation.py clip.mov naughty_kid ask --facing front
~/.claude/permission-buddy/kokoro-venv/bin/python tools/make_animation.py run.mov gadget_cat run --facing right
```

The tool finds the loop, crops around the character and writes a sprite sheet plus `animations.js` to `~/.claude/permission-buddy/web/`, outside the repo. The same rule applies: only use clips you have the right to use, and keep copyrighted characters on your own machine.

## Voices

Four options:

1. **macOS fallback** (no setup). The buddy uses the built-in "Rishi" voice.
1. **Kokoro, local, free and fast (recommended).** Four original Hindi cartoon characters built from Kokoro's own Hindi voices, shaped with pitch, speed and EQ:
   ```bash
   ./install_kokoro.sh     # ~1 GB: PyTorch + Kokoro, plus espeak-ng; switches the buddy to Kokoro
   ```
   | `buddy_voice` | Character |
   |---|---|
   | `naughty_kid` | bratty, giggly little kid (default) |
   | `naughty_kid_en` | the same kid with an American English voice |
   | `gadget_cat` | warm, slightly nasal robot-cat friend |
   | `lazy_boy` | whiny, sleepy schoolboy |
   | `silent_cat` | meows, gasps and gulps only |

   Each line is made once (a few seconds) and cached in `voices/kokoro-cache/`. Tune a character's voice, pitch, speed, EQ or lines in `kokoro_characters.py`; the cache refreshes on its own. Hear all four with:
   ```bash
   ~/.claude/permission-buddy/kokoro-venv/bin/python kokoro_characters.py samples/ && open samples/
   ```
2. **Chatterbox, local and free.**
   ```bash
   ./make_reference_voices.sh     # 8 synthetic starter voices (pitch-shifted macOS voices)
   ./install_chatterbox.sh        # ~5 GB: PyTorch + model weights; needs Python 3.11
   ```
   Pick the buddy's voice in `~/.claude/permission-buddy/config.json` with `"buddy_voice"`: `naughty_kid` (Chotu's voice: Chatterbox's own voice, pitched up, maximum emotion, no reference clip), `buddy`, `shinchan`, `doraemon`, `nobita`, `samay`, `bassi`, `didi` or `sensei` (these are **style names**, see the note below). Tune emotion (`exaggeration`), pace (`cfg_weight`) and `pitch` per voice in `~/.claude/permission-buddy/voices/voices.json`.

   **Speed:** on a base Apple-silicon Mac, one sentence took 1 to 3 minutes to generate. So the alert lines are generated once and cached in `voices/cache/`; later alerts play instantly. The first alert after switching voices uses the fallback voice while the new line is made in the background. Pre-generate everything with:
   ```bash
   for voice in naughty_kid buddy shinchan doraemon nobita samay bassi didi sensei; do
     for kind in permission reminder; do
       python3 ~/.claude/permission-buddy/speak.py --cache "$voice" "$kind"
     done
   done
   ```
3. **ElevenLabs Voice Design.** `voice_design.py` creates original voices from text descriptions.
   ```bash
   echo 'ELEVENLABS_API_KEY=your_key' > ~/.claude/permission-buddy/.env
   python3 voice_design.py --dry-run          # see what it would make
   python3 voice_design.py                    # previews only, saved to ./previews
   python3 voice_design.py --save --only shinchan
   ```
   Saving voices may use ElevenLabs credits. Never commit your `.env`.

### About voices of real people and characters

The persona names are **styles** (for example, "cheeky small kid" or "dry deadpan comedian"). None of the voices clone any real person or voice actor, and the personality prompts tell the model not to claim to be a real person. **Please keep it that way**: only use reference clips of your own voice, or of people who have clearly agreed. Cloning someone's voice without consent is impersonation and may be illegal where you live.

## Clicky personas patch

`patches/clicky-voice-personas.patch` is a patch for [farzaa/clicky](https://github.com/farzaa/clicky) (MIT) that adds:

- a Voice picker with 8 personas and per-persona ElevenLabs voice settings
- spoken switching ("switch to Doraemon")
- a reply-in-the-language-you-spoke rule, and language auto-detect for OpenAI transcription

```bash
git clone https://github.com/farzaa/clicky.git
cd clicky
git am /path/to/claude-permission-buddy/patches/clicky-voice-personas.patch
```

Then follow Clicky's own README for the Cloudflare Worker and Xcode setup. Replace the placeholder ElevenLabs voice IDs in `leanring-buddy/VoicePersona.swift` with voices you have the rights to use. The patch is untested against newer Clicky versions and was not built in Xcode here.

## Uninstall

```bash
pkill -x PermissionBuddy
rm -rf ~/.claude/permission-buddy ~/.claude/hooks/permission-nag.sh ~/.claude/hooks/permission-request.py
cp ~/.claude/settings.json.bak-permission-buddy ~/.claude/settings.json   # restores your old hooks
```

## Troubleshooting

- **No sound from Hear or an alert:** run `~/.claude/permission-buddy/trigger.sh preview "naughty_kid permission"`, then look at `~/.claude/permission-buddy/speak.log`, which records every line the app speaks, every dashboard click and any voice error.
- **The card never shows:** restart Claude Code sessions that were open when you installed.

## Known limitations

- macOS only. The overlay is tested on a single display plus one external display.
- Hooks cover Claude Code permission prompts and idle prompts; other apps' permission dialogs aren't detected.
- While the card waits for a click, answering in the terminal may not be possible on every Claude Code version; use *answer in the terminal instead* on the card, or wait for it to hand back.
- The buddy app starts at its first alert (or run `open ~/.claude/permission-buddy/PermissionBuddy.app`), so the menu bar icon and Control-Shift-A work once it's running.
- The first spoken answer takes ~20 seconds while the Kokoro model loads; later ones take a few seconds.
- Chatterbox is slow on modest hardware (see above), so only fixed alert lines are spoken through it.

## License

MIT. See [LICENSE](LICENSE). Chatterbox is MIT-licensed by Resemble AI; Clicky is MIT-licensed by its author; three.js is MIT-licensed.
