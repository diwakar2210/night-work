#!/usr/bin/env python3
"""Stop hook: keeps an active night shift working until its deadline.

Output shape (honored by both Claude Code and Codex Stop hooks):
- Keep the turn going            -> {"decision": "block", "reason": "..."}
- Let the turn end               -> no top-level "decision"
  (optional context rides in hookSpecificOutput.additionalContext)

- No .night-work/ACTIVE          -> let it end (inert, silent)
- Before the deadline             -> keep working
- At the deadline (once)          -> block with WRAP UP NOW, write
                                     .night-work/wrap-requested
- After the grace period          -> let it end ("wrap-up overdue")
- DEADLINE missing or corrupt     -> block with "wrap up now" (fail safe)
"""

import json
import os
import sys
import time


def out(keep_working, reason=""):
    if keep_working:
        payload = {"decision": "block", "reason": reason}
    elif reason:
        payload = {
            "hookSpecificOutput": {
                "hookEventName": "Stop",
                "additionalContext": reason,
            }
        }
    else:
        payload = {}
    print(json.dumps(payload))
    return 0


def main():
    root = os.environ.get("NIGHT_WORK_ROOT") or os.getcwd()
    nw = os.path.join(root, ".night-work")

    active = os.path.join(nw, "ACTIVE")
    if not os.path.exists(active):
        return out(False)

    deadline_file = os.path.join(nw, "DEADLINE")
    try:
        with open(deadline_file, encoding="utf-8") as fh:
            deadline = int(fh.readline().split()[0])
    except Exception:
        return out(
            True,
            "DEADLINE missing or corrupt — WRAP UP NOW: finish the current "
            "item, write result.md, then delete .night-work/ACTIVE",
        )

    now = int(time.time())
    try:
        grace = max(0, int(os.environ.get("NIGHT_WORK_WRAP_GRACE_SECONDS", "900")))
    except ValueError:
        grace = 900
    wrap_marker = os.path.join(nw, "wrap-requested")

    if now < deadline:
        return out(True, f"keep working — {deadline - now}s until the deadline")

    if not os.path.exists(wrap_marker):
        with open(wrap_marker, "w", encoding="utf-8") as fh:
            fh.write("1")
        return out(
            True,
            "WRAP UP NOW: finish the current item, write result.md, "
            "then delete .night-work/ACTIVE",
        )

    if now - deadline >= grace:
        return out(False, "wrap-up overdue — ending the turn")

    # The morning report is the deliverable: do not settle without it.
    # (Checked at the project root — the canonical location — or state dir.)
    report_at_root = os.path.join(root, "result.md")
    report_in_state = os.path.join(nw, "result.md")
    if not (os.path.exists(report_at_root) or os.path.exists(report_in_state)):
        return out(
            True,
            "WRAP UP: write result.md (from templates/report.md) and render "
            "result.html NOW, then delete .night-work/ACTIVE",
        )

    return out(True, "wrap-up in progress")


if __name__ == "__main__":
    sys.exit(main())