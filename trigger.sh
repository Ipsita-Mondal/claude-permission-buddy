#!/bin/bash
# Usage: trigger.sh <permission|reminder|request|request_done|clear> [message or request id]
# Writes the trigger file the buddy watches, launching the buddy if needed.
SUPPORT_DIRECTORY="$HOME/.claude/permission-buddy"
EVENT_NAME="${1:-permission}"
MESSAGE_TEXT="${2:-}"

if [ "$EVENT_NAME" != "clear" ] && ! pgrep -x PermissionBuddy >/dev/null; then
  if [ -d "$SUPPORT_DIRECTORY/PermissionBuddy.app" ]; then
    # launched through macOS (not as a child of the terminal) so it gets its own
    # microphone / speech-recognition permission for push-to-talk
    open -g "$SUPPORT_DIRECTORY/PermissionBuddy.app"
  else
    nohup "$SUPPORT_DIRECTORY/PermissionBuddy" >/dev/null 2>&1 &
  fi
  sleep 1.5   # let the web view load before the trigger is read
fi

python3 -I - "$SUPPORT_DIRECTORY/trigger.json" "$EVENT_NAME" "$MESSAGE_TEXT" <<'PY'
import json, sys, time
path, event, message = sys.argv[1:4]
with open(path, "w") as trigger_file:
    json.dump({"event": event, "message": message, "ts": time.time()}, trigger_file)
PY
