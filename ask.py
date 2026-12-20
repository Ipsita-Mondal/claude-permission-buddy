#!/usr/bin/env python3
"""Push-to-talk answers: asks Claude a spoken question in the buddy's personality.

usage: ask.py CHARACTER QUESTION      prints the answer (one or two short sentences)

Uses your own Claude Code login through `claude -p`, with no tools, no hooks and no
saved session, so asking the buddy never touches your files or wakes the buddy's hooks.
"""
import os
import shutil
import subprocess
import sys

PERSONAS = {
    "naughty_kid": (
        "You are Chotu, a cheeky five-year-old cartoon kid who lives on the user's screen. "
        "You tease a little, giggle, sprinkle in light Hinglish (oyeee, arre, yaar), and love snacks, "
        "but your answer is still correct and useful."
    ),
    "gadget_cat": (
        "You are Tinku, a warm, helpful robot cat who lives on the user's screen and solves "
        "problems with imaginary gadgets. You are kind, a bit dramatic, and your answer is correct."
    ),
    "silent_cat": (
        "You are Mishmish, a nervous cat who lives on the user's screen. You only meow out loud, "
        "but this text is the translation of your meows: short, jumpy, a little anxious, and correct."
    ),
}

RULES = (
    " Reply in at most two short spoken sentences (under 40 words), plain text, no markdown, "
    "no lists, no emoji, nothing that is awkward to read aloud. If the question needs code or "
    "a command, say it in words briefly. Stay family-friendly."
)


def find_claude():
    extra = ["/opt/homebrew/bin", "/usr/local/bin", os.path.expanduser("~/.local/bin"),
             os.path.expanduser("~/.claude/local")]
    path = os.environ.get("PATH", "") + os.pathsep + os.pathsep.join(extra)
    return shutil.which("claude", path=path)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    character, question = sys.argv[1], sys.argv[2].strip()
    claude = find_claude()
    if not claude:
        print("I can't find Claude Code on this Mac, so I can't answer yet.")
        return
    persona = PERSONAS.get(character, PERSONAS["naughty_kid"]) + RULES
    try:
        result = subprocess.run(
            [claude, "-p", "--model", "haiku", "--system-prompt", persona, "--tools", "",
             "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence", question],
            capture_output=True, text=True, timeout=60, cwd=os.path.expanduser("~"),
            stdin=subprocess.DEVNULL,
        )
        answer = " ".join(result.stdout.split())
    except subprocess.TimeoutExpired:
        answer = ""
    print(answer or "Hmm, my brain froze for a second. Ask me again?")


if __name__ == "__main__":
    main()
