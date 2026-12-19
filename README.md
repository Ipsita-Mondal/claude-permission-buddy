# Claude Permission Buddy

A little character that **runs across your Mac screen and shouts "heyyyy broooo!"** when Claude Code is waiting for you to approve a permission, so you stop leaving it hanging.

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

## How it works

```
Claude Code Notification hook ──► hook/permission-nag.sh
                                     │  macOS notification
                                     │  trigger.sh ──► trigger.json
                                     ▼
                           PermissionBuddy (Swift overlay + WKWebView + three.js)
                                     │  wakes the character, runs corner to corner
                                     ▼
                                 speak.py ──► voice
```

| Piece | File |
|---|---|
| Overlay window, watches the trigger file, follows your mouse to the right display | `BuddyApp.swift` |
| 3D scene, animation, speech bubble | `web/main.js` |
| Hook that fires on permission prompts, re-nags, clears | `hook/permission-nag.sh` |
| Picks the voice engine and plays the line | `speak.py` |
| Local multi-voice text-to-speech server | `chatterbox_server.py` |

By default the buddy is **Bro-bot**, an original blue 3D robot. 

### Use your own character picture (optional, personal use)

If `web/sprite.js` exists, the buddy shows that picture instead of the robot, running along the bottom of the screen with swinging legs. Create it from any PNG you have the right to use:

```bash
python3 - <<'PY'
import base64
data = base64.b64encode(open("my-character.png", "rb").read()).decode()
open("web/sprite.js", "w").write('window.BUDDY_SPRITE="data:image/png;base64,%s";\n' % data)
PY
./install.sh
```

A white background is removed automatically. This repo deliberately does **not** include any copyrighted character artwork. If you use a picture of a copyrighted character, keep it on your own machine.

## Voices

Three options, from simplest to most flexible:

1. **macOS fallback** (no setup). The buddy uses the built-in "Rishi" voice.
2. **Chatterbox, local and free.**
   ```bash
   ./make_reference_voices.sh     # 8 synthetic starter voices (pitch-shifted macOS voices)
   ./install_chatterbox.sh        # ~5 GB: PyTorch + model weights; needs Python 3.11
   ```
   Pick the buddy's voice in `~/.claude/permission-buddy/config.json` with `"buddy_voice"`: `buddy`, `shinchan`, `doraemon`, `nobita`, `samay`, `bassi`, `didi` or `sensei` (these are **style names**, see the note below). Tune emotion (`exaggeration`), pace (`cfg_weight`) and `pitch` per voice in `~/.claude/permission-buddy/voices/voices.json`.

   **Speed:** on a base Apple-silicon Mac, one sentence took 1 to 3 minutes to generate. So the alert lines are generated once and cached in `voices/cache/`; later alerts play instantly. The first alert after switching voices uses the fallback voice while the new line is made in the background. Pre-generate everything with:
   ```bash
   for voice in buddy shinchan doraemon nobita samay bassi didi sensei; do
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
rm -rf ~/.claude/permission-buddy ~/.claude/hooks/permission-nag.sh
cp ~/.claude/settings.json.bak-permission-buddy ~/.claude/settings.json   # restores your old hooks
```

## Known limitations

- macOS only. The overlay is tested on a single display plus one external display.
- Hooks cover Claude Code permission prompts and idle prompts; other apps' permission dialogs aren't detected.
- Chatterbox is slow on modest hardware (see above), so only fixed alert lines are spoken through it.

## License

MIT. See [LICENSE](LICENSE). Chatterbox is MIT-licensed by Resemble AI; Clicky is MIT-licensed by its author; three.js is MIT-licensed.
