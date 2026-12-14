#!/usr/bin/env bash
# keep-awake.sh — stop the machine sleeping during a shift.
#   --check : print the platform (darwin | linux | windows | unknown)
#   --start : engage the platform's keep-awake (background)
#   --stop  : release it
# Windows note: powercfg timeouts are not restored to prior values — they are
# set to 0 during the shift and reset to 30 min on --stop (documented limit).
set -u

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
# pid file lives in the shift's state dir, not the plugin install dir.
ROOT="${NIGHT_WORK_ROOT:-$(pwd)}"
ROOT=$(printf '%s' "$ROOT" | sed 's/\\/\//g')
PID_FILE="$ROOT/.night-work/keep-awake.pid"

platform() {
  case "$(uname -s)" in
    Darwin) echo darwin ;;
    Linux) echo linux ;;
    MINGW* | MSYS* | CYGWIN*) echo windows ;;
    *) echo unknown ;;
  esac
}

case "${1:---check}" in
  --check)
    platform
    exit 0
    ;;
  --start)
    plat=$(platform)
    case "$plat" in
      darwin) mkdir -p "$ROOT/.night-work"; nohup caffeinate -dimsu >/dev/null 2>&1 & echo $! > "$PID_FILE" ;;
      linux) mkdir -p "$ROOT/.night-work"; nohup systemd-inhibit --what=idle --why="night-work shift" sleep infinity >/dev/null 2>&1 & echo $! > "$PID_FILE" ;;
      windows)
        powercfg /change standby-timeout-ac 0 >/dev/null 2>&1
        powercfg /change hibernate-timeout-ac 0 >/dev/null 2>&1
        powercfg /change monitor-timeout-ac 0 >/dev/null 2>&1
        ;;
    esac
    ;;
  --stop)
    plat=$(platform)
    case "$plat" in
      darwin | linux)
        if [ -f "$PID_FILE" ]; then
          kill "$(cat "$PID_FILE")" 2>/dev/null || true
          rm -f "$PID_FILE"
        fi
        ;;
      windows)
        powercfg /change standby-timeout-ac 30 >/dev/null 2>&1
        powercfg /change hibernate-timeout-ac 30 >/dev/null 2>&1
        powercfg /change monitor-timeout-ac 30 >/dev/null 2>&1
        ;;
    esac
    ;;
esac
exit 0