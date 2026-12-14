"""oracle-time.sh: internet time with system-clock cross-check.

Output: `<epoch> <ISO-utc> <tzname> verified|unverified`
exit 0 = any internet source answered; exit 1 = all failed (system fallback).
"""

import datetime
import json
import os

from conftest import SCRIPTS, run_script

ORACLE = SCRIPTS / "oracle-time.sh"

WTI = {
    "datetime": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f+00:00"),
    "timezone": "Asia/Taipei",
}


def fake_curl_script(tmp_path, mode):
    """Create a fake `curl` binary that answers based on the URL it gets."""
    if mode == "offline":
        return _write(tmp_path, ["#!/bin/sh", "exit 1"])
    if mode == "naive":
        naive = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).strftime(
            "%Y-%m-%dT%H:%M:%S.%f"
        )
        body = json.dumps({"dateTime": naive, "timeZone": "UTC"})
        return _write(tmp_path, [
            "#!/bin/sh",
            'case "$*" in',
            "  *worldtimeapi*) exit 1 ;;",
            f"  *timeapi*) printf '%s' '{body}' ;;",
            "esac",
        ])
    if mode == "timeapi":
        body = json.dumps({"dateTime": WTI["datetime"], "timeZone": "UTC"})
        return _write(tmp_path, [
            "#!/bin/sh",
            'case "$*" in',
            "  *worldtimeapi*) exit 1 ;;",
            f"  *timeapi*) printf '%s' '{body}' ;;",
            "esac",
        ])
    if mode == "offset":
        shifted = (
            datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=10)
        ).strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")
        body = json.dumps({"datetime": shifted, "timezone": "Etc/UTC"})
        return _write(tmp_path, [
            "#!/bin/sh",
            'case "$*" in',
            f"  *worldtimeapi*) printf '%s' '{body}' ;;",
            "  *timeapi*) exit 1 ;;",
            "esac",
        ])
    # worldtimeapi (default)
    body = json.dumps(WTI)
    return _write(tmp_path, [
        "#!/bin/sh",
        'case "$*" in',
        f"  *worldtimeapi*) printf '%s' '{body}' ;;",
        "  *timeapi*) exit 1 ;;",
        "esac",
    ])


def _write(tmp_path, lines):
    script = tmp_path / "fake-curl"
    script.write_text("\n".join(lines) + "\n", encoding="utf-8")
    script.chmod(0o755)
    return script


def run_oracle(tmp_path, mode):
    env = {**os.environ, "NIGHT_WORK_CURL": str(fake_curl_script(tmp_path, mode))}
    return run_script(ORACLE, cwd=tmp_path, env=env)


def test_oracle_offline_falls_back_system_unverified(tmp_path):
    out = run_oracle(tmp_path, "offline")
    assert out.returncode == 1
    assert out.stdout.strip().endswith("system unverified")


def test_oracle_parses_worldtimeapi(tmp_path):
    out = run_oracle(tmp_path, "worldtimeapi")
    assert out.returncode == 0, out.stderr
    epoch, iso, tz, state = out.stdout.split()
    assert state == "verified"
    assert tz == "Asia/Taipei"
    expected = int(datetime.datetime.fromisoformat(WTI["datetime"]).timestamp())
    assert abs(int(epoch) - expected) <= 1


def test_oracle_parses_timeapi_fallback(tmp_path):
    out = run_oracle(tmp_path, "timeapi")
    assert out.returncode == 0, out.stderr
    parts = out.stdout.split()
    assert parts[3] == "verified"
    assert parts[2] == "UTC"


def test_oracle_naive_datetime_treated_as_utc(tmp_path):
    """Offset-less dateTime (timeapi shape) is UTC, not local time —
    on a UTC+5:30 box the naive read would be off by -19800s."""
    out = run_oracle(tmp_path, "naive")
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().endswith("verified")
    epoch = int(out.stdout.split()[0])
    assert abs(epoch - int(datetime.datetime.now(datetime.timezone.utc).timestamp())) <= 5


def test_oracle_flags_large_local_offset(tmp_path):
    out = run_oracle(tmp_path, "offset")
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().endswith("unverified")