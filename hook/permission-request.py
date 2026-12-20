#!/usr/bin/env python3
"""Claude Code PermissionRequest hook: shows the request on the buddy's Allow/Deny card and
answers Claude Code with your click.

Hands the question back to Claude Code's normal terminal prompt (exit 0, no output) when:
the buddy app isn't installed or doesn't show the card within a few seconds, "card" is false
in ~/.claude/permission-buddy/config.json, you click "answer in terminal", or nobody clicks
within "card_wait_seconds" (default 90).
"""
import json
import os
import signal
import subprocess
import sys
import time
import uuid

SUPPORT_DIRECTORY = os.path.expanduser("~/.claude/permission-buddy")
REQUESTS_DIRECTORY = os.path.join(SUPPORT_DIRECTORY, "requests")
ANSWERS_DIRECTORY = os.path.join(SUPPORT_DIRECTORY, "answers")
TRIGGER = os.path.join(SUPPORT_DIRECTORY, "trigger.sh")


def read_config():
    try:
        with open(os.path.join(SUPPORT_DIRECTORY, "config.json")) as config_file:
            return json.load(config_file)
    except Exception:
        return {}


def describe(tool_name, tool_input):
    """A short title and the detail to show for the request."""
    tool_input = tool_input if isinstance(tool_input, dict) else {}
    if tool_name == "Bash":
        return tool_input.get("description") or "Run a command", tool_input.get("command", "")
    if tool_name in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        verb = "Create or overwrite" if tool_name == "Write" else "Edit"
        return f"{verb} a file", path
    if tool_name in ("WebFetch", "WebSearch"):
        return ("Open a web page" if tool_name == "WebFetch" else "Search the web",
                tool_input.get("url") or tool_input.get("query") or "")
    if tool_name.startswith("mcp__"):
        parts = tool_name.split("__")
        title = f"Use {parts[1]}: {parts[-1]}" if len(parts) >= 3 else tool_name
        return title, json.dumps(tool_input, ensure_ascii=False)[:300]
    return f"Use {tool_name}", json.dumps(tool_input, ensure_ascii=False)[:300]


def find_host_app():
    """The app Claude Code is running in (Terminal, iTerm, Cursor, VS Code...): walk up the
    process tree to the first process inside a .app bundle."""
    pid = os.getppid()
    for _ in range(25):
        try:
            line = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True,
                                  text=True, timeout=2).stdout.strip()
        except Exception:
            return None, None
        if not line:
            return None, None
        parent, _, command = line.partition(" ")
        if ".app/" in command:
            app_path = command[: command.index(".app/") + 4]
            name = os.path.basename(app_path)[:-4]
            return {"iTerm": "iTerm", "Code": "VS Code"}.get(name, name), app_path
        if not parent.strip().isdigit() or int(parent) <= 1:
            return None, None
        pid = int(parent)
    return None, None


def git_branch(folder):
    try:
        branch = subprocess.run(["git", "-C", folder, "branch", "--show-current"], capture_output=True,
                                text=True, timeout=2).stdout.strip()
        return branch or None
    except Exception:
        return None


def answer(decision):
    body = {"behavior": decision}
    if decision == "deny":
        body["message"] = "The user denied this from the permission buddy's card."
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": body}}))


def main():
    try:
        request = json.load(sys.stdin)
    except Exception:
        return
    config = read_config()
    if not config.get("card", True) or not os.path.exists(TRIGGER):
        return

    request_id = uuid.uuid4().hex[:12]
    tool_name = request.get("tool_name", "a tool")
    title, detail = describe(tool_name, request.get("tool_input"))
    folder = request.get("cwd", "")
    app_name, app_path = find_host_app()
    home = os.path.expanduser("~")
    card = {
        "id": request_id,
        "tool": tool_name,
        "project": os.path.basename(folder.rstrip("/")) or "Claude Code",
        "folder": ("~" + folder[len(home):]) if folder.startswith(home) else folder,
        "branch": git_branch(folder) if folder else None,
        "app": app_name or "your terminal",
        "appPath": app_path,
        "title": title,
        "detail": detail[:600],
        "waitSeconds": int(config.get("card_wait_seconds", 90)),
    }
    os.makedirs(REQUESTS_DIRECTORY, exist_ok=True)
    os.makedirs(ANSWERS_DIRECTORY, exist_ok=True)
    request_path = os.path.join(REQUESTS_DIRECTORY, request_id + ".json")
    seen_path = os.path.join(REQUESTS_DIRECTORY, request_id + ".seen")
    answer_path = os.path.join(ANSWERS_DIRECTORY, request_id + ".json")
    with open(request_path, "w") as request_file:
        json.dump(card, request_file)
    subprocess.run([TRIGGER, "request", request_id], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=10)

    def hand_back(*_):
        subprocess.run([TRIGGER, "request_done", request_id], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=10)
        for path in (request_path, seen_path, answer_path):
            try:
                os.remove(path)
            except OSError:
                pass
        os._exit(0)

    # Claude Code stops the hook if it no longer needs the answer: take the card down.
    signal.signal(signal.SIGTERM, hand_back)
    signal.signal(signal.SIGINT, hand_back)
    signal.signal(signal.SIGHUP, hand_back)

    started = time.time()
    decision = None
    try:
        while True:
            time.sleep(0.15)
            elapsed = time.time() - started
            if os.path.exists(answer_path):
                with open(answer_path) as answer_file:
                    decision = json.load(answer_file).get("decision")
                break
            if elapsed > 5 and not os.path.exists(seen_path):
                break                       # the buddy never showed the card
            if elapsed > card["waitSeconds"]:
                subprocess.run([TRIGGER, "request_done", request_id], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=10)
                break
    finally:
        for path in (request_path, seen_path, answer_path):
            try:
                os.remove(path)
            except OSError:
                pass
    if decision in ("allow", "deny"):
        answer(decision)
    # anything else: no output, so Claude Code asks in the terminal as usual


if __name__ == "__main__":
    main()
