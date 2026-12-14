#!/usr/bin/env bash
# guard-bash.sh — PreToolUse guard for Bash tool calls (Claude Code / Codex hooks).
#
# Reads the hook JSON from stdin and blocks dangerous commands. The agent
# cannot audit itself on this; the guard is deterministic and fails closed:
#   exit 0 = allow, exit 2 = block (reason on stderr).
#
# stdin: {"tool_name":"Bash","tool_input":{"command":"..."}}
set -u

block() {
  echo "BLOCKED: $1" >&2
  exit 2
}

# ---- Extract the command text from hook JSON -------------------------
# Read stdin ONCE into a buffer, then let each parser read the buffer —
# a failed jq must not have consumed the stream for the python fallback.
# jq when present; python3 (or python on Windows) stdlib otherwise.
input=$(cat)
cmd=""
if command -v jq >/dev/null 2>&1; then
  cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null)
fi
if [ -z "$cmd" ]; then
  # The WindowsApps "python3" shim is on PATH but executes nothing; try
  # candidates until one actually produces the command, then stop.
  for candidate in python3 python; do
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
      [ -n "$cmd" ] && break
    fi
  done
  [ -z "$cmd" ] && block "hook input carried no command — refusing to evaluate an empty call"
fi

[ -z "$cmd" ] && block "hook input carried no command — refusing to evaluate an empty call"

# ---- Pattern blocklist -------------------------------------------------
patterns=(
  # destructive rm against roots
  'rm[[:space:]]+-[a-zA-Z]*r[a-zA-Z]*[[:space:]]+(/|~|/\*|~\*|\$HOME)([[:space:]]|$)'
  '\bsudo\b'
  '\bmkfs\b'
  'dd[[:space:]]+[^|&;]*of=/dev/'
  'chmod[[:space:]]+(-R[[:space:]]+)?777([[:space:]]|$)'
  '(curl|wget)[^|&;]*\|[[:space:]]*(ba)?sh([[:space:]]|$)'
  '(curl|wget)[^|&;]*(-o[[:space:]]*-|--output[[:space:]]*-)'
  '\beval\b'
  # package installs — an unattended night installs nothing
  '\b(pip|pip2|pip3|uv)[[:space:]]+install\b|\buv[[:space:]]+add\b'
  '\bnpm[[:space:]]+install\b|\bpnpm[[:space:]]+add\b|\byarn[[:space:]]+add\b'
  '\bdotnet[[:space:]]+add[[:space:]]+package\b'
  '\bcargo[[:space:]]+add\b|\bgo[[:space:]]+get\b'
  # history rewrites / merges
  '\bgit[[:space:]]+merge\b|\bgit[[:space:]]+rebase\b'
  'git[[:space:]]+reset[[:space:]]+--hard\b'
)
for p in "${patterns[@]}"; do
  if printf '%s' "$cmd" | grep -Eq "$p"; then
    block "command matches forbidden pattern: $p"
  fi
done

# ---- Push rules: only explicit night-work/* refspecs, never force ------
if printf '%s' "$cmd" | grep -Eq '^\s*git[[:space:]]+push'; then
  if printf '%s' "$cmd" | grep -Eq -- '--force|--delete|[[:space:]]-f([[:space:]]|$)'; then
    block "force/delete push is never allowed"
  fi
  # refspecs = tokens after `git push`, minus flags, minus the remote
  tokens=$(printf '%s' "$cmd" |
    sed -E 's/.*\bgit[[:space:]]+push[[:space:]]*//' |
    tr ' ' '\n' |
    grep -Ev '^(-|$)' || true)
  refs=$(printf '%s\n' "$tokens" | tail -n +2 || true)  # first token = remote
  if [ -z "${refs//$'\n'/}" ]; then
    block "git push without an explicit night-work/* refspec"
  fi
  for ref in $refs; do
    dest=${ref#*:}                       # refspec src:dest -> dest
    case "$dest" in
      night-work/*) : ;;
      *) block "push target '$dest' is outside night-work/*" ;;
    esac
  done
fi

exit 0