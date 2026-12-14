#!/usr/bin/env bash
# guard-write.sh — PreToolUse guard for Write/Edit/MultiEdit/NotebookEdit.
# Delegates to guard-write.py (same directory) using a python that actually
# executes — the WindowsApps "python3" shim is on PATH but runs nothing.
#
# Exit 0 = allow, 2 = block. Fails closed: no working python means block.
set -u

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

PY=""
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import json, os' >/dev/null 2>&1; then
    PY="$candidate"
    break
  fi
done

if [ -z "$PY" ]; then
  echo "BLOCKED: no working python3 available for the write guard" >&2
  exit 2
fi

exec "$PY" "$SCRIPT_DIR/guard-write.py"