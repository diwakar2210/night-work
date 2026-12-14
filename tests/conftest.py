"""Shared harness for testing the bash/python scripts: run them via bash with
controlled stdin/cwd/env, exactly as Claude Code / Codex hooks would."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "plugins" / "night-work" / "scripts"


def _git_bash() -> str:
    """Resolve Git Bash explicitly. On Windows, bare `bash` on PATH is the
    WSL system32 shim, which cannot open Windows paths — never use it."""
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    for candidate in (Path(pf) / "Git" / "bin" / "bash.exe",
                      Path(pf86) / "Git" / "bin" / "bash.exe"):
        if candidate.exists():
            return str(candidate)
    found = shutil.which("bash")
    if found and "system32" not in found.lower():
        return found
    raise RuntimeError("Git Bash not found — required to run script tests")


BASH = _git_bash()


def run_py(script, args=(), stdin="", cwd=None, env=None):
    """Run a python script with the test interpreter (for non-bash scripts)."""
    return subprocess.run(
        [sys.executable, str(script), *args],
        input=stdin,
        text=True,
        capture_output=True,
        cwd=cwd or REPO_ROOT,
        env={**os.environ, **(env or {})},
    )


def run_script(script, args=(), stdin="", cwd=None, env=None):
    """Run `bash <script> <args>` with `stdin`; return CompletedProcess.

    `cwd` defaults to REPO_ROOT, `env` is merged over os.environ.
    `script` may be a Path; it is passed to bash as a POSIX path.
    """
    cmd = script.as_posix() if isinstance(script, Path) else str(script).replace(os.sep, "/")
    return subprocess.run(
        [BASH, cmd, *args],
        input=stdin,
        text=True,
        capture_output=True,
        cwd=cwd or REPO_ROOT,
        env={**os.environ, **(env or {})},
    )


@pytest.fixture
def scripts():
    return SCRIPTS