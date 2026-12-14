"""Smoke test: the script-test harness itself runs bash and reports misses."""

from conftest import SCRIPTS, run_script


def test_run_script_runs_bash_and_missing_script_is_not_zero(tmp_path):
    out = run_script(SCRIPTS / "does-not-exist-yet.sh", [], cwd=tmp_path)
    assert out.returncode != 0