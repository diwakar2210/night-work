#!/usr/bin/env python3
"""Stop hook: keeps an active night shift working until its deadline.

- No .night-work/ACTIVE            -> reply "continue" (inert, no output noise)
- Before the deadline               -> reply "continue" (keep working)
- At the deadline (once)            -> reply "continue" with WRAP UP NOW, write
                                       .night-work/wrap-requested
- After the grace period            -> reply "stop" (let the turn end)
- DEADLINE missing or corrupt       -> reply "stop" (fail safe: wrap up now)

Reply JSON: {"hookSpecificOutput":{"hookEventName":"Stop",
"decision":"continue"|"stop","reason":"..."}}
"""

import json
import os
import sys
import time


def out(decision, reason):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "Stop",
            "decision": decision,
            "reason": reason,
        }
    }))
    return 0


def main():
    root = os.environ.get("NIGHT_WORK_ROOT") or os.getcwd()
    nw = os.path.join(root, ".night-work")

    active = os.path.join(nw, "ACTIVE")
    if not os.path.exists(active):
        return out("continue", "no active night shift")

    deadline_file = os.path.join(nw, "DEADLINE")
    try:
        with open(deadline_file, encoding="utf-8") as fh:
            deadline = int(fh.readline().split()[0])
    except Exception:
        return out("stop", "DEADLINE missing or corrupt — wrap up now (fail safe)")

    now = int(time.time())
    grace = int(os.environ.get("NIGHT_WORK_WRAP_GRACE_SECONDS", "900"))
    wrap_marker = os.path.join(nw, "wrap-requested")

    if now < deadline:
        return out("continue", f"keep working — {deadline - now}s until the deadline")

    if not os.path.exists(wrap_marker):
        with open(wrap_marker, "w", encoding="utf-8") as fh:
            fh.write("1")
        return out(
            "continue",
            "WRAP UP NOW: finish the current item, write result.md, "
            "then delete .night-work/ACTIVE",
        )

    if now - deadline >= grace:
        return out("stop", "wrap-up overdue — ending the turn")

    return out("continue", "wrap-up in progress")


if __name__ == "__main__":
    sys.exit(main())