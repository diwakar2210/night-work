"""Harness packaging: JSON validity + every hook command resolves to a
script that exists inside the plugin. The hooks.json shape mirrors the
sibling i-want-to-sleep plugin (Claude Code merges hooks/hooks.json;
Codex's manifest points at the same file)."""

import json

from conftest import REPO_ROOT, SCRIPTS, run_script

PLUGIN = REPO_ROOT / "plugins" / "night-work"


def test_claude_plugin_manifest():
    manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "night-work"


def test_codex_plugin_manifest_points_at_hooks_and_skills():
    manifest = json.loads((PLUGIN / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "night-work"
    assert manifest["hooks"] == "./hooks/hooks.json"
    assert manifest["skills"] == "./skills/"
    assert (PLUGIN / "skills").is_dir()


def test_hooks_resolve_to_existing_scripts():
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    names = []
    for entries in hooks.values():
        for entry in entries:
            for hook in entry.get("hooks", []):
                if hook["type"] == "command":
                    names.append(hook["command"].split("/")[-1].strip('"'))
    assert names, "hooks.json must register command hooks"
    for name in names:
        assert (SCRIPTS / name).exists(), f"hooks.json references missing script: {name}"


def test_marketplace_files_point_at_the_plugin():
    for path in (
        REPO_ROOT / ".claude-plugin" / "marketplace.json",
        REPO_ROOT / ".agents" / "plugins" / "marketplace.json",
    ):
        market = json.loads(path.read_text(encoding="utf-8"))
        source = market["plugins"][0]["source"]
        assert (REPO_ROOT / source).is_dir(), f"{path} source {source!r} missing"


def test_scripts_have_executable_bit_in_index():
    """Hooks invoke these files directly — mode 100755 in the git index or
    fresh POSIX clones get Permission denied. (100644 on Windows index
    default is exactly how this bug shipped once.)"""
    import subprocess

    out = subprocess.run(
        ["git", "ls-files", "-s"], cwd=REPO_ROOT, text=True, capture_output=True, check=True
    )
    modes = {}
    for line in out.stdout.splitlines():  # "<mode> <blob> <stage>\t<path>"
        modes[line.rsplit("\t", 1)[-1].strip('"')] = line.split()[0]
    for rel in (
        "bin/nightwork",
        "install.sh",
        "plugins/night-work/scripts/guard-bash.sh",
        "plugins/night-work/scripts/guard-write.sh",
        "plugins/night-work/scripts/guard-write.py",
        "plugins/night-work/scripts/heartbeat.sh",
        "plugins/night-work/scripts/keep-awake.sh",
        "plugins/night-work/scripts/oracle-time.sh",
        "plugins/night-work/scripts/stop-hook.py",
        "plugins/night-work/scripts/stop-hook.sh",
        "plugins/night-work/scripts/watchdog.sh",
    ):
        assert modes.get(rel) == "100755", f"{rel} mode is {modes.get(rel)}, want 100755"


def test_stop_hook_wrapper_runs(tmp_path):
    """stop-hook.sh must find a working python and delegate decision JSON."""
    out = run_script(SCRIPTS / "stop-hook.sh", stdin="{}", cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    payload = json.loads(out.stdout)
    assert "decision" not in payload  # inert: no ACTIVE in this tmp dir