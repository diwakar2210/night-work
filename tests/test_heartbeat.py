"""heartbeat.sh: PostToolUse liveness marker. Inert when no shift is active."""

import os
import re

from conftest import SCRIPTS, run_script

HEARTBEAT = SCRIPTS / "heartbeat.sh"


def _night_work(tmp_path, active=True):
    nw = tmp_path / ".night-work"
    nw.mkdir(exist_ok=True)
    if active:
        (nw / "ACTIVE").write_text("1")
    return nw


def test_heartbeat_inert_without_active(tmp_path):
    nw = _night_work(tmp_path, active=False)
    out = run_script(HEARTBEAT, cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    assert not (nw / "heartbeat").exists()


def test_heartbeat_writes_on_active_run(tmp_path):
    _night_work(tmp_path, active=True)
    out = run_script(HEARTBEAT, cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    stamp = (tmp_path / ".night-work" / "heartbeat").read_text().strip()
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", stamp), stamp


def test_heartbeat_respects_night_work_root_env(tmp_path):
    nw = _night_work(tmp_path, active=True)  # decoy state in the cwd
    other = tmp_path / "elsewhere"
    (other / ".night-work").mkdir(parents=True)
    (other / ".night-work" / "ACTIVE").write_text("1")
    env = {**os.environ, "NIGHT_WORK_ROOT": str(other)}
    out = run_script(HEARTBEAT, cwd=tmp_path, env=env)
    assert out.returncode == 0, out.stderr
    assert (other / ".night-work" / "heartbeat").exists()
    assert not (nw / "heartbeat").exists()