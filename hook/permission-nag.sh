#!/bin/bash
# Claude Code permission alert: wakes the 3D buddy ("heyyyy broooo"), shows a macOS
# notification, and re-nags every 40s until you answer.  `permission-nag.sh clear` stops it.
BUDDY="$HOME/.claude/permission-buddy/trigger.sh"
STATE_DIR="${TMPDIR:-/tmp}claude-permission-nag"
mkdir -p "$STATE_DIR"
PID_FILE="$STATE_DIR/nag.pid"

stop_nag() { [ -f "$PID_FILE" ] && kill "$(cat "$PID_FILE")" 2>/dev/null; rm -f "$PID_FILE"; }

if [ "$1" = "clear" ]; then
  stop_nag
  pgrep -x PermissionBuddy >/dev/null && "$BUDDY" clear
  exit 0
fi

INPUT=$(cat)
MESSAGE=$(printf '%s' "$INPUT" | python3 -c 'import sys,json
try: print(json.load(sys.stdin).get("message","Claude needs your attention"))
except Exception: print("Claude needs your attention")' 2>/dev/null)
[ -z "$MESSAGE" ] && MESSAGE="Claude needs your attention"

stop_nag
osascript -e "display notification \"$MESSAGE\" with title \"Claude is waiting for you\" sound name \"Glass\"" >/dev/null 2>&1
"$BUDDY" permission "$MESSAGE"

(
  for _ in 1 2 3 4 5 6 7 8; do
    sleep 40
    "$BUDDY" reminder "$MESSAGE"
  done
  rm -f "$PID_FILE"
) >/dev/null 2>&1 &
echo $! > "$PID_FILE"
disown
exit 0
