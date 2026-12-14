#!/usr/bin/env bash
# watchdog.sh — liveness watchdog for an active night shift.
#
# When .night-work/ACTIVE exists and the heartbeat is older than
# NIGHT_WORK_QUIET_MIN (default 30) minutes, appends a line to
# .night-work/STALLED. With NIGHT_WORK_WATCHDOG_KILL=1 it also kills the
# agent process (NIGHT_WORK_AGENT, default claude).
#
# NIGHT_WORK_WATCHDOG_DRYRUN=1 runs exactly one check and exits (tests do
# this); otherwise it loops every NIGHT_WORK_WATCHDOG_INTERVAL seconds.
set -u

ROOT="${NIGHT_WORK_ROOT:-$(pwd)}"
ROOT=$(printf '%s' "$ROOT" | sed 's/\\/\//g')
QUIET="${NIGHT_WORK_QUIET_MIN:-30}"
INTERVAL="${NIGHT_WORK_WATCHDOG_INTERVAL:-60}"
KILL_AGENT="${NIGHT_WORK_WATCHDOG_KILL:-0}"
AGENT="${NIGHT_WORK_AGENT:-claude}"

check_once() {
  [ -f "$ROOT/.night-work/ACTIVE" ] || return 0

  HB="$ROOT/.night-work/heartbeat"
  if [ -f "$HB" ]; then
    # Portable mtime: GNU `stat -c %Y`, BSD/macOS `stat -f %m`
    # (GNU `date -r file` means epoch-seconds on BSD — unusable here).
    mtime=$(stat -c %Y "$HB" 2>/dev/null || stat -f %m "$HB" 2>/dev/null || echo 0)
    age=$(( $(date +%s) - mtime ))
  else
    age=999999
  fi

  if [ "$age" -gt $((QUIET * 60)) ]; then
    mkdir -p "$ROOT/.night-work"
    # Overwrite, don't append forever: STALLED is current-state, not a log.
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) no heartbeat for ${age}s agent=$AGENT" > "$ROOT/.night-work/STALLED"
    if [ "$KILL_AGENT" = "1" ]; then
      pkill -f "(^|[/ ])${AGENT}($| )" 2>/dev/null || true
    fi
  fi
}

if [ "${NIGHT_WORK_WATCHDOG_DRYRUN:-0}" = "1" ]; then
  check_once
  exit 0
fi

while true; do
  check_once
  sleep "$INTERVAL"
done