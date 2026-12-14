"""omp / pi / opencode skins + the tracker-init skill.

String-level contract checks (the harness runtimes are not available in
this dev environment; the omp smoke is manual — see plugin READMEs).
What IS pinned here: file placement, hook registrations, the shared
scripts being the policy source, no bare `any` in the TS, and the
init skill's absolute-path rule.
"""

from conftest import REPO_ROOT

PI_EXT = REPO_ROOT / "plugins" / "pi" / "extensions" / "night-work.ts"
OMP_EXT = REPO_ROOT / "plugins" / "omp" / "extensions" / "night-work.ts"
OC_PLUGIN = REPO_ROOT / "plugins" / "opencode" / ".opencode" / "plugins" / "night-work.ts"
INIT_SKILL = REPO_ROOT / "plugins" / "night-work" / "skills" / "night-work-init" / "SKILL.md"


def read(path):
    return path.read_text(encoding="utf-8")


def test_pi_extension_registers_guards_and_stop_loop():
    src = read(PI_EXT)
    for needle in ("tool_call", "tool_result", "agent_before_settle", "continue: true",
                   "guard-bash.sh", "guard-write.sh", "heartbeat.sh", "stop-hook.sh",
                   "@earendil-works/pi-coding-agent", "findBash", "night_work_ask",
                   "registerTool"):
        assert needle in src, f"pi extension must contain {needle}"


def test_omp_extension_matches_pi_except_import():
    pi_src = read(PI_EXT)
    omp_src = read(OMP_EXT)
    assert "@oh-my-pi/pi-coding-agent" in omp_src
    assert "@earendil-works/pi-coding-agent" not in omp_src
    # same body modulo the import line
    assert omp_src.replace("@oh-my-pi/pi-coding-agent", "@earendil-works/pi-coding-agent") == pi_src


def test_opencode_plugin_registers_guards_and_idle_loop():
    src = read(OC_PLUGIN)
    for needle in ("tool.execute.before", "tool.execute.after", "session.idle",
                   "session.prompt", "guard-bash.sh", "guard-write.sh", "stop-hook.sh",
                   "findBash"):
        assert needle in src, f"opencode plugin must contain {needle}"


def test_no_bare_any_in_typescript_skins():
    for path in (PI_EXT, OMP_EXT, OC_PLUGIN):
        src = read(path)
        assert ": any" not in src, f"{path.name}: bare `: any`"
        assert "as any" not in src, f"{path.name}: bare `as any`"


def test_init_skill_declares_absolute_tracker_path():
    src = read(INIT_SKILL)
    for needle in ("absolute path", "night-work.yaml", "tracker", "complete path",
                   "night-work:night-work-init" ):
        assert needle in src, f"init skill must mention {needle!r}"
    # the non-negotiables
    assert "Absolute only" in src
    assert "must EXIST" in src


def test_skin_readmes_exist():
    for path in (
        REPO_ROOT / "plugins" / "pi" / "README.md",
        REPO_ROOT / "plugins" / "omp" / "README.md",
        REPO_ROOT / "plugins" / "opencode" / "README.md",
    ):
        assert path.exists(), f"missing {path}"