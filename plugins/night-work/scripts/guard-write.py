#!/usr/bin/env python3
"""Path guard core for Write/Edit/MultiEdit/NotebookEdit hook events.

Exit 0 = allow, 2 = block (reason on stderr AND in blocked.log).
Fails closed: ANY malformed input, unreadable allowlist, or unexpected
state blocks — a crash (exit 1) would be read as "allow" by the harness,
so nothing unhandled escapes this file.

- Root: env NIGHT_WORK_ROOT, else the hook's working directory.
- `.night-work/` is always writable (contract, ledger, heartbeat, ...).
- Allowlist: <root>/.night-work/allowlist — one repo-relative path or dir
  per line, '#' comments, UTF-8 (a BOM is tolerated). Missing file:
  everything inside the repo root is allowed. Present but empty/none:
  nothing is allowed.
- Paths normalized (expanduser, absolutized against root, dot segments
  resolved) and compared as directories: `/repo` never matches
  `/repo-copy`, `/repo/x/y` is inside `/repo/x`.
"""

import json
import os
import sys
from datetime import datetime, timezone


def norm(path: str, root: str) -> str:
    path = os.path.expanduser(path)
    if not os.path.isabs(path):
        path = os.path.join(root, path)
    return os.path.normpath(path)


def inside(child: str, parent: str) -> bool:
    child = os.path.normcase(child)
    parent = os.path.normcase(parent)
    return child == parent or child.startswith(parent + os.sep)


ROOT = norm(os.environ.get("NIGHT_WORK_ROOT") or os.getcwd(), os.getcwd())


def block(reason: str) -> None:
    print(f"BLOCKED: {reason}", file=sys.stderr)
    log = os.path.join(ROOT, ".night-work", "blocked.log")
    try:
        os.makedirs(os.path.dirname(log), exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(f"{stamp} BLOCKED: {reason}\n")
    except OSError:
        pass
    sys.exit(2)


def main() -> None:
    try:
        raw = sys.stdin.read()
        data = json.loads(raw)
    except Exception:
        block("unparseable hook input")
    if not isinstance(data, dict):
        block("hook input is not a JSON object")
    ti = data.get("tool_input", data)
    if not isinstance(ti, dict):
        block("hook input carried no tool_input object")
    target = ti.get("file_path") or ti.get("path")
    if not isinstance(target, str) or not target:
        block("hook input carried no usable file path")

    path = norm(target, ROOT)
    if not inside(path, ROOT):
        block(f"target is outside the repo root: {target}")

    state_dir = norm(os.path.join(ROOT, ".night-work"), ROOT)
    if inside(path, state_dir):
        sys.exit(0)  # the shift's own state is always writable

    allowlist_file = os.path.join(ROOT, ".night-work", "allowlist")
    if os.path.exists(allowlist_file):
        try:
            with open(allowlist_file, encoding="utf-8-sig") as fh:
                lines = fh.readlines()
        except (OSError, UnicodeError):
            block("allowlist present but unreadable")
        entries = []
        for line in lines:
            line = line.strip()
            if line and not line.startswith("#"):
                entries.append(norm(line, ROOT))
        if not entries:
            block("allowlist is empty — nothing may be written tonight")
        if not any(inside(path, entry) for entry in entries):
            block(f"target is outside the contract allowlist: {target}")

    sys.exit(0)


if __name__ == "__main__":
    main()