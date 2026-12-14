"""Shared harness for testing the bash/python scripts: run them via bash with
controlled stdin/cwd/env, exactly as Claude Code / Codex hooks would."""

import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"


def run_script(script, args=(), stdin="", cwd=None, env=None):
    """Run `bash <script> <args>` with `stdin`; return CompletedProcess.

    `cwd` defaults to REPO_ROOT, `env` is merged over os.environ.
    """
    return subprocess.run(
        ["bash", str(script), *args],
        input=stdin,
        text=True,
        capture_output=True,
        cwd=cwd or REPO_ROOT,
        env={**os.environ, **(env or {})},
    )


@pytest.fixture
def scripts():
    return SCRIPTS