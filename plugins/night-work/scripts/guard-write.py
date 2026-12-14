#!/usr/bin/env python3
"""Path guard core for Write/Edit/MultiEdit/NotebookEdit hook events.

Exit 0 = allow, 2 = block (reason on stderr).
- Root: env NIGHT_WORK_ROOT, else the hook's working directory.
- Always writable: <root>/.night-work (contract, ledger, heartbeat, ...).
- Allowlist: <root>/.night-work/allowlist, one repo-relative path or dir
  per line, '#' comments. Missing file: everything inside the repo root is
  allowed. Present but empty: nothing is allowed (fail closed).
- Paths are normalized (expanduser, absolutize against root, resolve
  dot segments) and compared as directories, so `/repo` never matches
  `/repo-copy` and `/repo/x/y` is inside `/repo/x`.
"""

import json
import os
import sys


def norm(path: str, root: str) -> str:
    path = os.path.expanduser(path)
    if not os.path.isabs(path):
        path = os.path.join(root, path)
    return os.path.normpath(path)


def inside(child: str, parent: str) -> bool:
    child = os.path.normcase(child)
    parent = os.path.normcase(parent)
    return child == parent or child.startswith(parent + os.sep)


def block(reason: str) -> None:
    print(f"BLOCKED: {reason}", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    root = norm(os.environ.get("NIGHT_WORK_ROOT") or os.getcwd(), os.getcwd())
    try:
        data = json.load(sys.stdin)
    except Exception:
        block("unparseable hook input")
    if not isinstance(data, dict):
        block("hook input is not a JSON object")
    ti = data.get("tool_input", data)
    if not isinstance(ti, dict):
        block("hook input carried no tool_input object")
    target = ti.get("file_path") or ti.get("path")
    if not target:
        block("hook input carried no file path")

    path = norm(target, root)
    if not inside(path, root):
        block(f"target is outside the repo root: {target}")

    state_dir = norm(os.path.join(root, ".night-work"), root)
    if inside(path, state_dir):
        sys.exit(0)  # the shift's own state is always writable

    allowlist_file = os.path.join(root, ".night-work", "allowlist")
    if os.path.exists(allowlist_file):
        entries = []
        with open(allowlist_file, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#"):
                    entries.append(norm(line, root))
        if not entries:
            block("allowlist is empty — nothing may be written tonight")
        if not any(inside(path, entry) for entry in entries):
            block(f"target is outside the contract allowlist: {target}")

    sys.exit(0)


if __name__ == "__main__":
    main()