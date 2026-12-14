#!/usr/bin/env bash
# oracle-time.sh — internet time with a system-clock cross-check.
#
# The local clock is not trusted: people change it. This script asks two
# internet sources (worldtimeapi.org primary, timeapi.io fallback) and
# cross-checks the answer against the system clock. An offset > 300s marks
# the result unverified — it still prints, it just does not claim.
#
# Output: <epoch> <ISO-utc> <tzname> verified|unverified
# Exit: 0 = an internet source answered, 1 = all failed (system fallback).
set -u

CURL="${NIGHT_WORK_CURL:-curl}"
# Windows hook environments pass C:\... paths; bash needs forward slashes.
CURL=$(printf '%s' "$CURL" | sed 's/\\/\//g')

PY=""
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import json' >/dev/null 2>&1; then
    PY="$candidate"
    break
  fi
done

json=""
tz=""
for url in "https://worldtimeapi.org/api/ip" "https://timeapi.io/api/Time/current/zone?timeZone=UTC"; do
  body=$("$CURL" -fsS --max-time 10 "$url" 2>/dev/null) || continue
  [ -n "$PY" ] || continue
  parsed=$(printf '%s' "$body" | "$PY" -c '
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    raise SystemExit(1)
if isinstance(d, dict) and "datetime" in d:
    print(d["datetime"], d.get("timezone", "Etc/UTC"))
elif isinstance(d, dict) and "dateTime" in d:
    print(d["dateTime"], d.get("timeZone", "Etc/UTC"))
else:
    raise SystemExit(1)
' 2>/dev/null) || continue
  json=$(printf '%s' "$parsed" | cut -d' ' -f1)
  tz=$(printf '%s' "$parsed" | cut -d' ' -f2-)
  [ -n "$json" ] && break
done

local_epoch=$(date -u +%s)

if [ -n "$json" ] && [ -n "$PY" ]; then
  epoch=$(printf '%s' "$json" | "$PY" -c '
import sys
import datetime
try:
    print(int(datetime.datetime.fromisoformat(sys.stdin.read().strip()).timestamp()))
except Exception:
    raise SystemExit(1)
' 2>/dev/null) || epoch=""
  if [ -n "$epoch" ]; then
    delta=$((local_epoch - epoch))
    [ "$delta" -lt 0 ] && delta=$(( -delta ))
    if [ "$delta" -le 300 ]; then
      state="verified"
    else
      state="unverified"
    fi
    echo "$epoch $json $tz $state"
    exit 0
  fi
fi

echo "$local_epoch $(date -u +%Y-%m-%dT%H:%M:%SZ) system unverified"
exit 1