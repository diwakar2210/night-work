"""stop-hook.py: Claude Code Stop-hook — keeps the shift alive until the
deadline, requests wrap-up at it, lets the turn go after a grace period,
and fails safe on corrupt state.

Reply JSON: {"hookSpecificOutput":{"hookEventName":"Stop",
"decision":"continue"|"stop","reason":"..."}}
"""

import json
import os
import time

from conftest import SCRIPTS, run_py

STOP = SCRIPTS / "stop-hook.py"


def run_stop(tmp_path, **env):
    return run_py(STOP, stdin="{}", cwd=tmp_path, env={**os.environ, **env})


def _state(tmp_path, active=True, deadline_offset=0, wrap_requested=False):
    nw = tmp_path / ".night-work"
    nw.mkdir(exist_ok=True)
    if active:
        (nw / "ACTIVE").write_text("1")
    if deadline_offset is not None:
        (nw / "DEADLINE").write_text(f"{int(time.time()) + deadline_offset}\n")
    if wrap_requested:
        (nw / "wrap-requested").write_text("1")
    return nw


def _blocked(out):
    """Stop schema (both harnesses): {"decision": "block"} keeps the turn
    going; omit decision to let it end."""
    return json.loads(out.stdout).get("decision") == "block"


def test_stop_inert_without_active(tmp_path):
    _state(tmp_path, active=False)
    out = run_stop(tmp_path)
    assert out.returncode == 0, out.stderr
    assert not _blocked(out)  # let the turn end; no shift is active
    assert not (tmp_path / ".night-work" / "wrap-requested").exists()


def test_stop_continues_before_deadline(tmp_path):
    _state(tmp_path, deadline_offset=3600)
    out = run_stop(tmp_path)
    assert _blocked(out)
    assert "WRAP UP" not in out.stdout


def test_stop_wraps_up_at_deadline(tmp_path):
    nw = _state(tmp_path, deadline_offset=-1)
    out = run_stop(tmp_path)
    assert _blocked(out)
    assert "WRAP UP" in out.stdout
    assert (nw / "wrap-requested").exists()


def test_stop_lets_go_after_grace(tmp_path):
    _state(tmp_path, deadline_offset=-2000, wrap_requested=True)
    out = run_stop(tmp_path, NIGHT_WORK_WRAP_GRACE_SECONDS="600")
    assert not _blocked(out)

    assert "decision" not in json.loads(out.stdout)


def test_stop_stays_during_grace(tmp_path):
    _state(tmp_path, deadline_offset=-60, wrap_requested=True)
    out = run_stop(tmp_path, NIGHT_WORK_WRAP_GRACE_SECONDS="600")
    assert _blocked(out)


def test_stop_grace_malformed_env_falls_back(tmp_path):
    _state(tmp_path, deadline_offset=-60, wrap_requested=True)
    out = run_stop(tmp_path, NIGHT_WORK_WRAP_GRACE_SECONDS="abc")
    assert out.returncode == 0, out.stderr
    assert _blocked(out)  # default grace 900 -> still wrapping up


def test_stop_grace_blocks_until_report_exists(tmp_path):
    """Wrap-up requested but no result.md yet -> keep the model alive with
    an explicit write-the-report instruction (the morning deliverable)."""
    _state(tmp_path, deadline_offset=-60, wrap_requested=True)
    out = run_stop(tmp_path, NIGHT_WORK_WRAP_GRACE_SECONDS="600")
    assert _blocked(out)
    assert "result.md" in out.stdout


def test_stop_grace_releases_to_wrapup_progress_with_report(tmp_path):
    _state(tmp_path, deadline_offset=-60, wrap_requested=True)
    (tmp_path / "result.md").write_text("# report\n")
    out = run_stop(tmp_path, NIGHT_WORK_WRAP_GRACE_SECONDS="600")
    assert _blocked(out)
    assert "wrap-up in progress" in out.stdout


def test_stop_corrupt_deadline_fails_safe(tmp_path):
    _state(tmp_path)
    (tmp_path / ".night-work" / "DEADLINE").write_text("garbage")
    out = run_stop(tmp_path)
    assert _blocked(out)  # fail safe: keep the model alive to wrap up
    assert "DEADLINE" in out.stdout
    assert "WRAP UP" in out.stdout