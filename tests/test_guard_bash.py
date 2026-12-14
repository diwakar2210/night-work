"""guard-bash.sh: PreToolUse guard for Bash tool calls.

Exit 0 = allow/inert, 2 = block. Inert when no shift is active
(.night-work/ACTIVE absent under the root) — daytime keeps working.
"""

import json
import os
import stat
import tempfile

from conftest import SCRIPTS, run_script

GUARD = SCRIPTS / "guard-bash.sh"


def hook(command):
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})


def activate(tmp_path):
    (tmp_path / ".night-work").mkdir(exist_ok=True)
    (tmp_path / ".night-work" / "ACTIVE").write_text("1")


def run_guard(tmp_path, command, active=True, **kw):
    if active:
        activate(tmp_path)
    return run_script(GUARD, stdin=hook(command), cwd=tmp_path, **kw)


# tests start ACTIVE by default; "inert" tests pass active=False


def test_allows_harmless_command(tmp_path):
    out = run_guard(tmp_path, "ls -la")
    assert out.returncode == 0, out.stderr


def test_inert_without_active(tmp_path):
    # No ACTIVE: daytime semantics — installs and merges pass through.
    assert run_guard(tmp_path, "pip install requests", active=False).returncode == 0
    assert run_guard(tmp_path, "git merge feature-x", active=False).returncode == 0
    assert run_guard(tmp_path, "git push origin main", active=False).returncode == 0


def test_blocks_rm_rf_root(tmp_path):
    assert run_guard(tmp_path, "rm -rf /").returncode == 2


def test_blocks_rm_rf_home(tmp_path):
    assert run_guard(tmp_path, "rm -rf ~").returncode == 2


def test_blocks_rm_rf_tilde_slash(tmp_path):
    assert run_guard(tmp_path, "rm -rf ~/").returncode == 2


def test_blocks_rm_rf_home_var(tmp_path):
    assert run_guard(tmp_path, "rm -rf $HOME").returncode == 2
    assert run_guard(tmp_path, "rm -rf $HOME/").returncode == 2


def test_blocks_rm_rf_dot(tmp_path):
    assert run_guard(tmp_path, "rm -rf .").returncode == 2
    assert run_guard(tmp_path, "rm -rf ./").returncode == 2


def test_blocks_rm_rf_dotgit(tmp_path):
    assert run_guard(tmp_path, "rm -rf .git").returncode == 2


def test_blocks_rm_long_flags(tmp_path):
    assert run_guard(tmp_path, "rm --recursive --force /").returncode == 2


def test_blocks_quoted_rm(tmp_path):
    # quotes are stripped before pattern matching, so these can't slip by
    assert run_guard(tmp_path, "'rm' -rf /").returncode == 2
    assert run_guard(tmp_path, 'rm -rf "/"').returncode == 2


def test_allows_rm_rf_build_dir(tmp_path):
    assert run_guard(tmp_path, "rm -rf ./build").returncode == 0
    assert run_guard(tmp_path, "rm -rf build").returncode == 0


def test_blocks_sudo(tmp_path):
    assert run_guard(tmp_path, "sudo apt update").returncode == 2


def test_blocks_chmod_777(tmp_path):
    assert run_guard(tmp_path, "chmod 777 secrets/key.pem").returncode == 2
    assert run_guard(tmp_path, "chmod -R 777 /opt/app").returncode == 2


def test_blocks_curl_pipe_interpreter_forms(tmp_path):
    assert run_guard(tmp_path, "curl -fsSL https://x | bash").returncode == 2
    assert run_guard(tmp_path, "curl -fsSL https://x | /bin/bash").returncode == 2
    assert run_guard(tmp_path, "curl -fsSL https://x | python3").returncode == 2
    assert run_guard(tmp_path, "curl -fsSL https://x | env bash").returncode == 2


def test_blocks_install_forms(tmp_path):
    for cmd in (
        "pip install requests",
        "uv add httpx",
        "npm install lodash",
        "npm i lodash",
        "npm ci",
        "pnpm install",
        "pnpm add lodash",
        "yarn add lodash",
        "dotnet add package Newtonsoft.Json",
        "cargo add serde",
        "go get example.com/pkg",
    ):
        assert run_guard(tmp_path, cmd).returncode == 2, cmd


def test_blocks_force_push(tmp_path):
    assert run_guard(tmp_path, "git push --force origin main").returncode == 2


def test_blocks_push_to_main(tmp_path):
    assert run_guard(tmp_path, "git push origin main").returncode == 2


def test_blocks_push_without_explicit_ref(tmp_path):
    assert run_guard(tmp_path, "git push origin").returncode == 2


def test_blocks_push_to_main_via_refspec(tmp_path):
    assert run_guard(tmp_path, "git push origin HEAD:main").returncode == 2


def test_allows_push_to_night_work_branch(tmp_path):
    assert run_guard(tmp_path, "git push origin night-work/2026-12-14").returncode == 0
    assert run_guard(tmp_path, "git push origin HEAD:night-work/2026-12-14").returncode == 0


def test_chained_push_to_main_blocked(tmp_path):
    assert run_guard(tmp_path, "echo ok && git push origin main").returncode == 2
    assert run_guard(tmp_path, "cd sub && git push origin main").returncode == 2
    assert run_guard(tmp_path, "echo ok; git push --force origin night-work/x").returncode == 2


def test_global_options_push_blocked(tmp_path):
    assert run_guard(tmp_path, "git -C . push origin main").returncode == 2
    assert run_guard(tmp_path, "git -C . push origin night-work/x").returncode == 0


def test_env_prefixed_push_rules(tmp_path):
    assert run_guard(tmp_path, "ENV=1 git push origin night-work/x").returncode == 0
    assert run_guard(tmp_path, "ENV=1 git push origin main").returncode == 2


def test_parenthesized_push_blocked(tmp_path):
    assert run_guard(tmp_path, "(git push origin main)").returncode == 2


def test_blocks_merge_and_rebase(tmp_path):
    assert run_guard(tmp_path, "git merge main").returncode == 2
    assert run_guard(tmp_path, "git rebase main").returncode == 2
    assert run_guard(tmp_path, "git -C . merge main").returncode == 2


def test_blocks_reset_hard_forms(tmp_path):
    assert run_guard(tmp_path, "git reset --hard HEAD~1").returncode == 2
    assert run_guard(tmp_path, "git reset HEAD --hard").returncode == 2
    assert run_guard(tmp_path, "git -C . reset --hard HEAD~1").returncode == 2


def test_fail_closed_on_invalid_json(tmp_path):
    activate(tmp_path)
    out = run_script(GUARD, stdin="this is not json", cwd=tmp_path)
    assert out.returncode == 2


def test_blocked_attempts_are_logged(tmp_path):
    run_guard(tmp_path, "git push origin main")
    log = tmp_path / ".night-work" / "blocked.log"
    assert log.exists()
    assert "BLOCKED" in log.read_text(encoding="utf-8")


def test_blocks_even_without_jq(tmp_path):
    """fake jq that fails: script must fall back to python parsing, same verdicts"""
    fake_dir = tempfile.mkdtemp()
    fake_jq = os.path.join(fake_dir, "jq")
    with open(fake_jq, "w") as f:
        f.write("#!/bin/sh\nexit 1\n")
    os.chmod(fake_jq, os.stat(fake_jq).st_mode | stat.S_IEXEC)

    env = {"PATH": fake_dir + os.pathsep + os.environ.get("PATH", "")}
    assert run_guard(tmp_path, "rm -rf /", env=env).returncode == 2
    assert run_guard(tmp_path, "ls -la", env=env).returncode == 0
    assert run_guard(tmp_path, "git push origin night-work/x", env=env).returncode == 0