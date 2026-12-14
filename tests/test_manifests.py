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


def test_stop_hook_wrapper_runs(tmp_path):
    """stop-hook.sh must find a working python and delegate decision JSON."""
    out = run_script(SCRIPTS / "stop-hook.sh", stdin="{}", cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    decision = json.loads(out.stdout)["hookSpecificOutput"]["decision"]
    assert decision == "continue"  # inert: no ACTIVE in this tmp dir