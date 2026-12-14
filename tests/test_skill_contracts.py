"""Skills ↔ repo consistency: every script/template the skills reference
must exist, and the contract template must carry the sections the runner
skill's procedures depend on."""

import re
from pathlib import Path

from conftest import REPO_ROOT

PLUGIN = REPO_ROOT / "plugins" / "night-work"
SKILLS = PLUGIN / "skills"
SCRIPTS = PLUGIN / "scripts"
TEMPLATES = PLUGIN / "templates"

CONTRACT_SECTIONS = [
    "Goal",
    "Mode & Deadline",
    "Sources",
    "Items",
    "Scope Rules",
    "Budget",
    "Checkpoints",
    "Log",
]


def skill_texts():
    texts = []
    for skill_dir in SKILLS.iterdir():
        md = skill_dir / "SKILL.md"
        if md.exists():
            texts.append(md.read_text(encoding="utf-8"))
    return texts


def test_all_referenced_scripts_exist():
    missing = []
    for text in skill_texts():
        for match in re.findall(r"`([^`]*\.(?:sh|py))`", text):
            name = match.split("/")[-1]
            if not (SCRIPTS / name).exists():
                missing.append((name, match))
    assert not missing, f"skills reference missing scripts: {missing}"


def test_contract_template_has_required_sections():
    contract = (TEMPLATES / "contract.md").read_text(encoding="utf-8")
    missing = [s for s in CONTRACT_SECTIONS if f"## {s}" not in contract]
    assert not missing, f"contract template missing sections: {missing}"


def test_runner_skill_mentions_state_contract_points():
    runner = (SKILLS / "run" / "SKILL.md").read_text(encoding="utf-8")
    for needle in ("result.md", "blocked.log", "ACTIVE", "ledger.md", "contract.md", "STALLED"):
        assert needle in runner, f"runner skill must mention {needle}"


def test_readme_documents_real_skill_commands():
    """Claude skills run as /<plugin>:<skill>; Codex as $<skill>. The old
    `/night-work` fast-path typed in four places did nothing."""
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "/night-work:plan" in readme
    wake = (SKILLS / "wake" / "SKILL.md").read_text(encoding="utf-8")
    assert "/night-work:wake" in wake


def test_planner_skill_mentions_deadline_allowlist_branch():
    planner = (SKILLS / "plan" / "SKILL.md").read_text(encoding="utf-8")
    for needle in ("DEADLINE", "allowlist", "branch_prefix", "oracle-time.sh",
                   "contract.md", "ledger.md", "ACTIVE", "AskUserQuestion", "night_work_ask"):
        assert needle in planner, f"planner skill must mention {needle}"


def test_wake_skill_wip_stopped_contract():
    wake = (SKILLS / "wake" / "SKILL.md").read_text(encoding="utf-8")
    assert "WIP-STOPPED" in wake
    assert "ACTIVE" in wake
    assert "result.md" in wake