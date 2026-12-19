#!/usr/bin/env python3
"""Adds the permission-buddy hooks to ~/.claude/settings.json (backs it up first)."""
import json
import os
import shutil

settings_path = os.path.expanduser("~/.claude/settings.json")
hook_command = "~/.claude/hooks/permission-nag.sh"

settings = {}
if os.path.exists(settings_path):
    shutil.copy(settings_path, settings_path + ".bak-permission-buddy")
    with open(settings_path) as settings_file:
        settings = json.load(settings_file)

hooks = settings.setdefault("hooks", {})

def add_hook(event_name, command, matcher=None):
    entries = hooks.setdefault(event_name, [])
    for entry in entries:
        for hook in entry.get("hooks", []):
            if hook.get("command") == command:
                return  # already installed
    entry = {"hooks": [{"type": "command", "command": command}]}
    if matcher:
        entry["matcher"] = matcher
    entries.append(entry)

add_hook("Notification", hook_command, matcher="permission_prompt|idle_prompt")
for event_name in ("PostToolUse", "UserPromptSubmit", "Stop"):
    add_hook(event_name, hook_command + " clear")

with open(settings_path, "w") as settings_file:
    json.dump(settings, settings_file, indent=2)
print("hooks installed in", settings_path)
