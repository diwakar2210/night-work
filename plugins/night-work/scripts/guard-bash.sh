#!/usr/bin/env bash
# guard-bash.sh — PreToolUse guard for Bash tool calls (Claude Code / Codex hooks).
#
# Reads the hook JSON from stdin and blocks dangerous commands. The agent
# cannot audit itself on this; the guard is deterministic and fails closed:
#   exit 0 = allow, exit 2 = block (reason on stderr AND in blocked.log).
#
# stdin: {"tool_name":"Bash","tool_input":{"command":"..."}}
#
# Inert unless a shift is active (.night-work/ACTIVE under the root) —
# daytime installs/merges in unrelated sessions must keep working.
set -u

ROOT="${NIGHT_WORK_ROOT:-$(pwd)}"
ROOT=$(printf '%s' "$ROOT" | sed 's/\\/\//g')
# A stale NIGHT_WORK_ROOT must not silently disarm the gate: hooks run with
# cwd = the project root, so if the env root has no ACTIVE but cwd does,
# the env root is wrong — fall back to cwd.
if [ ! -f "$ROOT/.night-work/ACTIVE" ] && [ -f "$(pwd)/.night-work/ACTIVE" ]; then
  ROOT=$(pwd)
fi
[ -f "$ROOT/.night-work/ACTIVE" ] || exit 0

block() {
  echo "BLOCKED: $1" >&2
  mkdir -p "$ROOT/.night-work" 2>/dev/null || true
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) BLOCKED: $1" >> "$ROOT/.night-work/blocked.log" 2>/dev/null || true
  exit 2
}

# ---- Extract the command text from hook JSON -------------------------
# Read stdin ONCE into a buffer, then let each parser read the buffer —
# a failed jq must not have consumed the stream for the python fallback.
# jq when present; python3/python (probed — ghosts excluded) stdlib otherwise.
input=$(cat)
cmd=""
PY=""
if command -v jq >/dev/null 2>&1; then
  cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null)
fi
if [ -z "$cmd" ]; then
  for candidate in python3 python; do
    # Skip the WindowsApps store shim by resolved path — costs a spawn otherwise.
    case "$(command -v "$candidate" 2>/dev/null)" in *WindowsApps*) continue ;; esac
    if command -v "$candidate" >/dev/null 2>&1; then
      cmd=$(printf '%s' "$input" | "$candidate" -c '
import json, sys
try:
    d = json.load(sys.stdin)
    ti = d.get("tool_input", d)
    print(ti.get("command", ""))
except Exception:
    pass
' 2>/dev/null)
      [ -n "$cmd" ] && PY="$candidate" && break
    fi
  done
  [ -z "$cmd" ] && block "hook input carried no command — refusing to evaluate an empty call"
fi

# Quote-stripped copy for pattern matching ('rm' -rf / must not slip by).
cmd_nq=$(printf '%s' "$cmd" | tr -d "\"'")

# ---- Pattern blocklist -------------------------------------------------
patterns=(
  # destructive rm: surgical targets only (./build stays legal), long flags work
  'rm([[:space:]]+(-[^[:space:]]+|--[a-zA-Z-]+))*[[:space:]]+(/|~|~/|\$HOME/?|\.git|\./|\.|/\*|\*|\.\.)([[:space:]]|[;|&]|$)'
  '\bsudo\b'
  '\bmkfs\b'
  'dd[[:space:]]+[^|&;]*of=/dev/'
  'chmod[[:space:]]+(-R[[:space:]]+)?777([[:space:]]|$)'
  '(curl|wget)[^|&;]*\|[[:space:]]*(/[^[:space:]]*/)?(env[[:space:]]+)?(ba(sh)?|[rz]?sh|python[23]?|perl|ruby)\b'
  '(curl|wget)[^|&;]*(-o[[:space:]]*-|--output[[:space:]]*-)'
  '\beval\b'
  # package installs — an unattended night installs nothing
  '\b(pip|pip2|pip3|uv)[[:space:]]+install\b|\buv[[:space:]]+add\b'
  '\bnpm[[:space:]]+(install|i|ci)\b'
  '\b(pnpm|yarn)[[:space:]]+(install|add)\b'
  '\bdotnet[[:space:]]+add[[:space:]]+package\b'
  '\bcargo[[:space:]]+add\b|\bgo[[:space:]]+get\b'
  # history rewrites / merges (git global options allowed in between)
  'git([[:space:]]+(-(C|c)([[:space:]]+[^[:space:]]+|[^[:space:]]+)|(--[a-zA-Z-]+(=)?[^[:space:]]*)))*[[:space:]]+(merge|rebase)\b'
  'git([[:space:]]+(-(C|c)([[:space:]]+[^[:space:]]+|[^[:space:]]+)|(--[a-zA-Z-]+(=)?[^[:space:]]*)))*[[:space:]]+reset\b[^;|&]*--hard\b'
)
for p in "${patterns[@]}"; do
  if printf '%s' "$cmd_nq" | grep -Eq "$p"; then
    block "command matches forbidden pattern: $p"
  fi
done

# ---- Push rules: every `git push` segment (split on shell separators),
# only explicit <prefix>/* refspecs, never force/delete. -----------------
if printf '%s' "$cmd_nq" | grep -qwE 'git'; then
  verdict=""
  candidates="python3 python"
  [ -n "$PY" ] && candidates="$PY python3 python"
  for candidate in $candidates; do
    case "$(command -v "$candidate" 2>/dev/null)" in *WindowsApps*) continue ;; esac
    if command -v "$candidate" >/dev/null 2>&1; then
      verdict=$(printf '%s' "$cmd_nq" | "$candidate" -c '
import os, re, sys
prefix = os.environ.get("NIGHT_WORK_BRANCH_PREFIX", "night-work").rstrip("/") + "/"
cmd = sys.stdin.read()
for seg in re.split(r"&&|\|\||[;|\n]", cmd):
    s = seg.strip().lstrip("(").strip()
    s = re.sub(r"^command\s+", "", s)
    s = re.sub(r"^([A-Za-z_][A-Za-z0-9_]*=\S+\s+)+", "", s)
    if not s:
        continue
    first = s.split(None, 1)[0]
    if first != "git" and not first.endswith("/git"):
        continue
    toks = s.split()[1:]
    i = 0
    while i < len(toks) and toks[i].startswith("-"):
        t = toks[i]
        i += 2 if t in ("-C", "-c", "--git-dir", "--exec-path") else 1
    if i >= len(toks) or toks[i] != "push":
        continue
    rest = toks[i + 1:]
    if any(t == "-f" or t == "--delete" or t.startswith("--force") for t in rest):
        print("BLOCK"); sys.exit(0)
    args = []
    j = 0
    while j < len(rest):
        t = rest[j]
        if t in ("-o", "--push-option", "--repo"):
            j += 2
        elif t.startswith("-"):
            j += 1
        else:
            args.append(t); j += 1
    if len(args) < 2:
        print("BLOCK"); sys.exit(0)
    for ref in args[1:]:
        if not ref.split(":", 1)[-1].startswith(prefix):
            print("BLOCK"); sys.exit(0)
print("OK")
' 2>/dev/null)
      [ -n "$verdict" ] && break
    fi
  done
  [ "$verdict" = "BLOCK" ] && block "git push outside the shift branch or forced"
  if [ -z "$verdict" ] && printf '%s' "$cmd_nq" | grep -qw 'push'; then
    block "cannot verify the git push without a working python"
  fi
fi

exit 0