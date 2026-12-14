"""guard-write.sh: path guard for Write/Edit/MultiEdit/NotebookEdit hooks.

Exit 0 = allow/inert, 2 = block. Inert when no shift is ACTIVE.
env NIGHT_WORK_ROOT = repo root; allowlist at .night-work/allowlist
(repo-relative paths/dirs, one per line, # comments, UTF-8 w/ BOM tolerated).
The .night-work/ state dir is always writable (contract, ledger, heartbeat).
"""

import json
import os

from conftest import SCRIPTS, run_script

GUARD = SCRIPTS / "guard-write.sh"


def hook(path=None, tool="Write"):
    ti = {}
    if path is not None:
        ti["file_path"] = path
    return json.dumps({"tool_name": tool, "tool_input": ti})


def activate(tmp_path):
    (tmp_path / ".night-work").mkdir(exist_ok=True)
    (tmp_path / ".night-work" / "ACTIVE").write_text("1")


def run_guard(tmp_path, path, allowlist=None, active=True, **kw):
    env = {**os.environ, "NIGHT_WORK_ROOT": str(tmp_path)}
    if allowlist is not None:
        (tmp_path / ".night-work").mkdir(exist_ok=True)
        (tmp_path / ".night-work" / "allowlist").write_text(allowlist, encoding="utf-8")
    if active:
        activate(tmp_path)
    return run_script(GUARD, stdin=hook(path), cwd=tmp_path, env=env, **kw)


def run_guard_raw(tmp_path, stdin, active=True):
    env = {**os.environ, "NIGHT_WORK_ROOT": str(tmp_path)}
    if active:
        activate(tmp_path)
    return run_script(GUARD, stdin=stdin, cwd=tmp_path, env=env)


def test_allows_write_inside_repo_root(tmp_path):
    out = run_guard(tmp_path, str(tmp_path / "src" / "a.py"))
    assert out.returncode == 0, out.stderr


def test_blocks_write_outside_repo(tmp_path):
    outside = str(tmp_path).replace(tmp_path.name, "elsewhere") + "/x.py"
    assert run_guard(tmp_path, outside).returncode == 2


def test_blocks_tilde_outside(tmp_path):
    assert run_guard(tmp_path, os.path.expanduser("~/evil.py")).returncode == 2


def test_blocks_dotdot_escape(tmp_path):
    escaped = str(tmp_path / "sub" / ".." / ".." / "nighty-night" / "escape.py")
    assert run_guard(tmp_path, escaped).returncode == 2


def test_blocks_sibling_prefix_sneak(tmp_path):
    sibling = str(tmp_path) + "-copy/src/a.py"
    assert run_guard(tmp_path, sibling).returncode == 2


def test_allows_write_inside_allowed_dir(tmp_path):
    (tmp_path / "src").mkdir()
    out = run_guard(tmp_path, str(tmp_path / "src" / "a.py"), allowlist="src/\n")
    assert out.returncode == 0, out.stderr


def test_blocks_write_outside_allowlist(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "tests").mkdir()
    out = run_guard(tmp_path, str(tmp_path / "tests" / "a.py"), allowlist="src/\n")
    assert out.returncode == 2, out.stderr


def test_allows_state_dir_writes_always(tmp_path):
    out = run_guard(tmp_path, str(tmp_path / ".night-work" / "heartbeat"))
    assert out.returncode == 0, out.stderr


def test_blocks_everything_when_allowlist_empty(tmp_path):
    (tmp_path / "src").mkdir()
    out = run_guard(tmp_path, str(tmp_path / "src" / "a.py"), allowlist="# nothing yet\n")
    assert out.returncode == 2, out.stderr


def test_inert_without_active(tmp_path):
    """No ACTIVE: daytime semantics — even outside-allowlist writes pass."""
    (tmp_path / "tests").mkdir()
    out = run_guard(tmp_path, str(tmp_path / "tests" / "a.py"), allowlist="src/\n", active=False)
    assert out.returncode == 0, out.stderr


def test_fail_closed_on_missing_path_key(tmp_path):
    out = run_guard_raw(tmp_path, hook(None))
    assert out.returncode == 2


def test_fail_closed_on_invalid_json(tmp_path):
    out = run_guard_raw(tmp_path, "not json")
    assert out.returncode == 2


def test_fail_closed_on_non_string_path(tmp_path):
    payload = json.dumps({"tool_name": "Write", "tool_input": {"file_path": 42}})
    assert run_guard_raw(tmp_path, payload).returncode == 2


def test_handles_edit_tool_path_key(tmp_path):
    payload = json.dumps({"tool_name": "Edit", "tool_input": {"path": str(tmp_path / "x.py")}})
    out = run_guard_raw(tmp_path, payload)
    assert out.returncode == 0, out.stderr


def test_bom_allowlist_tolerated(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / ".night-work").mkdir()
    (tmp_path / ".night-work" / "allowlist").write_bytes(b"\xef\xbb\xbf" + "src/\n".encode("utf-8"))
    out = run_guard(tmp_path, str(tmp_path / "src" / "a.py"))
    assert out.returncode == 0, out.stderr


def test_bad_utf8_allowlist_blocks(tmp_path):
    (tmp_path / ".night-work").mkdir()
    (tmp_path / ".night-work" / "allowlist").write_bytes(b"\xff\xfe src/\n")
    out = run_guard(tmp_path, str(tmp_path / "src" / "a.py"))
    assert out.returncode == 2, out.stderr


def test_allowlist_as_directory_blocks(tmp_path):
    (tmp_path / ".night-work" / "allowlist").mkdir(parents=True)
    out = run_guard(tmp_path, str(tmp_path / "src" / "a.py"))
    assert out.returncode == 2, out.stderr


def test_blocked_attempts_are_logged(tmp_path):
    (tmp_path / "tests").mkdir()
    run_guard(tmp_path, str(tmp_path / "tests" / "a.py"), allowlist="src/\n")
    log = (tmp_path / ".night-work" / "blocked.log").read_text(encoding="utf-8")
    assert "BLOCKED" in log