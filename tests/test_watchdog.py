"""watchdog.sh + keep-awake.sh + bin/nightwork launcher."""

import os
import time

from conftest import REPO_ROOT, SCRIPTS, run_script

WATCHDOG = SCRIPTS / "watchdog.sh"
KEEP_AWAKE = SCRIPTS / "keep-awake.sh"
LAUNCHER = REPO_ROOT / "bin" / "nightwork"


def test_keep_awake_check_reports_platform(tmp_path):
    out = run_script(KEEP_AWAKE, ["--check"], cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() in ("darwin", "linux", "windows")


def test_watchdog_dryrun_no_active_is_quiet(tmp_path):
    out = run_script(WATCHDOG, cwd=tmp_path, env={"NIGHT_WORK_WATCHDOG_DRYRUN": "1"})
    assert out.returncode == 0, out.stderr
    assert not (tmp_path / ".night-work" / "STALLED").exists()


def test_watchdog_dryrun_stalls_on_stale_heartbeat(tmp_path):
    nw = tmp_path / ".night-work"
    nw.mkdir()
    (nw / "ACTIVE").write_text("1")
    (nw / "heartbeat").write_text("stale")
    stale = time.time() - 40 * 60
    os.utime(nw / "heartbeat", (stale, stale))
    env = {"NIGHT_WORK_WATCHDOG_DRYRUN": "1", "NIGHT_WORK_QUIET_MIN": "30"}
    out = run_script(WATCHDOG, cwd=tmp_path, env=env)
    assert out.returncode == 0, out.stderr
    assert (nw / "STALLED").exists()
    assert "40" in (nw / "STALLED").read_text()


def test_watchdog_dryrun_fresh_heartbeat_is_quiet(tmp_path):
    nw = tmp_path / ".night-work"
    nw.mkdir()
    (nw / "ACTIVE").write_text("1")
    (nw / "heartbeat").write_text("fresh")
    env = {"NIGHT_WORK_WATCHDOG_DRYRUN": "1", "NIGHT_WORK_QUIET_MIN": "30"}
    out = run_script(WATCHDOG, cwd=tmp_path, env=env)
    assert out.returncode == 0, out.stderr
    assert not (nw / "STALLED").exists()


def test_watchdog_stalled_is_current_state_not_append_log(tmp_path):
    nw = tmp_path / ".night-work"
    nw.mkdir()
    (nw / "ACTIVE").write_text("1")
    (nw / "heartbeat").write_text("stale")
    env = {"NIGHT_WORK_WATCHDOG_DRYRUN": "1", "NIGHT_WORK_QUIET_MIN": "30"}
    for minutes in (40, 50):
        stale = time.time() - minutes * 60
        os.utime(nw / "heartbeat", (stale, stale))
        out = run_script(WATCHDOG, cwd=tmp_path, env=env)
        assert out.returncode == 0, out.stderr
    content = (nw / "STALLED").read_text(encoding="utf-8")
    assert len(content.strip().splitlines()) == 1  # overwritten, not appended
    import re

    age = int(re.search(r"for (\d+)s", content).group(1))
    assert age > 50 * 60 - 60  # the newest check wins


def test_launcher_forwards_agent_arguments(tmp_path):
    agent = tmp_path / "fake-agent"
    agent.write_text('#!/bin/sh\nprintf "%%s" "$@" > %s/AGENT_ARGS\n' % str(tmp_path).replace("\\", "/"))
    agent.chmod(0o755)
    env = {"NIGHT_WORK_KEEP_AWAKE": "0", "NIGHT_WORK_ROOT": str(tmp_path)}
    out = run_script(LAUNCHER, [str(agent), "--dangerously-skip-permissions"], cwd=tmp_path, env=env)
    assert out.returncode == 0, out.stderr
    assert "--dangerously-skip-permissions" in (tmp_path / "AGENT_ARGS").read_text(encoding="utf-8")


def test_launcher_runs_agent_and_marks_incomplete_when_active_left(tmp_path):
    agent = tmp_path / "fake-agent"
    ground = str(tmp_path).replace("\\", "/")
    agent.write_text("#!/bin/sh\necho ran > %s/AGENT_RAN\n" % ground)
    agent.chmod(0o755)
    (tmp_path / ".night-work").mkdir()
    (tmp_path / ".night-work" / "ACTIVE").write_text("1")
    env = {"NIGHT_WORK_KEEP_AWAKE": "0", "NIGHT_WORK_ROOT": str(tmp_path)}
    out = run_script(LAUNCHER, [str(agent)], cwd=tmp_path, env=env)
    assert out.returncode == 0, out.stderr
    assert (tmp_path / "AGENT_RAN").exists()
    assert (tmp_path / ".night-work" / "INCOMPLETE.md").exists()


def test_launcher_no_incomplete_when_wrapped_up(tmp_path):
    agent = tmp_path / "fake-agent"
    agent.write_text("#!/bin/sh\nexit 0\n")
    agent.chmod(0o755)
    env = {"NIGHT_WORK_KEEP_AWAKE": "0", "NIGHT_WORK_ROOT": str(tmp_path)}
    out = run_script(LAUNCHER, [str(agent)], cwd=tmp_path, env=env)
    assert out.returncode == 0, out.stderr
    assert not (tmp_path / ".night-work" / "INCOMPLETE.md").exists()