#!/usr/bin/env bash
# install.sh — install night-work. Usage: install.sh [claude|codex|local]
#   claude  install into Claude Code via the marketplace (prints commands)
#   codex   install into Codex via the marketplace (prints commands)
#   local   copy the plugin into ~/.claude/plugins/night-work (no marketplace)
set -u

REPO_URL="https://github.com/diwakar2210/night-work"
PLUGIN_DIR="$(cd "$(dirname "$0")" && pwd)/plugins/night-work"

case "${1:-claude}" in
  claude)
    echo "1) add the marketplace:"
    echo "   claude plugin marketplace add \"$REPO_URL\""
    echo "2) install the plugin:"
    echo "   claude plugin install night-work@night-work --scope user"
    echo "3) unattended sessions: launch with"
    echo "   claude --dangerously-skip-permissions"
    echo "   (the plugin's hooks still guard everything; do NOT persist"
    echo "    bypassPermissions in project settings)"
    echo "   plus keep-awake:  nightwork   (bin/nightwork launcher)"
    ;;
  codex)
    echo "1) add the marketplace:"
    echo "   codex plugin marketplace add \"$REPO_URL\""
    echo "2) install the plugin:"
    echo "   codex plugin add night-work@night-work"
    echo "3) trust the hooks once — required, or nothing runs:"
    echo "   codex --yolo, then /hooks and trust night-work"
    echo "   then start sessions with: codex --yolo"
    ;;
  local)
    DEST="${2:-$HOME/.claude/plugins/night-work}"
    mkdir -p "$(dirname "$DEST")"
    rm -rf "$DEST"
    cp -R "$PLUGIN_DIR" "$DEST"
    echo "installed to $DEST"
    echo "use with: claude --plugin-dir \"$DEST\""
    ;;
  *)
    echo "usage: install.sh [claude|codex|local [dest]]" >&2
    exit 1
    ;;
esac