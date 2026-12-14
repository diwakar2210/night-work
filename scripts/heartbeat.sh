#!/usr/bin/env bash
# heartbeat.sh — PostToolUse liveness marker. Inert when no shift is active.
set -u

ROOT="${NIGHT_WORK_ROOT:-$(pwd)}"
# Windows hook environments pass C:\... roots; bash needs forward slashes.
ROOT=$(printf '%s' "$ROOT" | sed 's/\\/\//g')
[ -f "$ROOT/.night-work/ACTIVE" ] || exit 0

mkdir -p "$ROOT/.night-work"
date -u +%Y-%m-%dT%H:%M:%SZ > "$ROOT/.night-work/heartbeat"