#!/usr/bin/env bash
# stop-hook.sh — Claude Code / Codex "Stop" hook wrapper. Delegates to
# stop-hook.py with a python that actually executes (the WindowsApps
# "python3" shim is on PATH but runs nothing — probing beats trusting).
set -u

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

PY=""
for candidate in python3 python; do
  case "$(command -v "$candidate" 2>/dev/null)" in *WindowsApps*) continue ;; esac
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import json' >/dev/null 2>&1; then
    PY="$candidate"
    break
  fi
done

if [ -z "$PY" ]; then
  echo '{"decision":"block","reason":"no python available to evaluate the night-shift deadline"}'
  exit 0
fi

exec "$PY" "$SCRIPT_DIR/stop-hook.py"