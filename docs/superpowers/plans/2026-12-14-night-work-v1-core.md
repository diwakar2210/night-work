# night-work v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Ship a skill-first Night-Work plugin for Claude Code (first) and Codex that turns a goal + tracker/PDF sources into a guarded, budgeted, schedule-bound off-hours run, ending in a morning report — with zero servers and zero runtime dependencies beyond bash + python3 stdlib.

**Architecture:** The product is a plugin folder: `SKILL.md` files carry all procedures (plan / run / report / ledger / budget), `.night-work/` files carry state (contract.md, allowlist, ACTIVE, DEADLINE, heartbeat, blocked.log, ledger.md, result.md), and a thin deterministic layer of scripts enforces what an LLM cannot audit: command/write guards, heartbeat, stop-hook deadline, internet-time oracle, watchdog, keep-awake. The LLM ingests Excel/PDF/DOCX natively; a skill instruction covers the CSV-fallback for harnesses that cannot.

**Tech Stack:** bash (Git Bash on Windows), python3 stdlib only (no pip deps in shipped scripts; `jq` optional with graceful fallback), curl for the time oracle, pytest + uv for development tests of the scripts.

**Spec:** `docs/ideas/night-work.md`

## Global Constraints

- Shipped scripts use ONLY: bash, python3 stdlib, curl. No `jq` requirement (fallback parse via python3), no pip installs, no node.
- Must run on Windows (Git Bash) + macOS + Linux.
- Hooks are inert when `.night-work/ACTIVE` does not exist (exit 0, no output).
- Guards fail closed: when they cannot read their input or config, they BLOCK (exit code 2), never pass.
- Commit messages carry requirement IDs (`T-001: …`); branch prefix `night-work/`; pushes outside it blocked.
- DEADLINE file = Unix epoch + human ISO on one line; heartbeat = ISO timestamp file; allowlist = one path per line, relative to repo root.
- The oracle never claims internet verification it did not get: offline ⇒ marker `unverified`, exit code signals it.

## Review Focus

1. Hook/script runs in a repo with no `.night-work/` directory at all → inert exit 0, no stderr noise.
2. `guard-bash.sh` with **no jq installed** → still parses stdin JSON (python3 fallback) and blocks/prohibits identically.
3. `guard-write.sh` path normalization: `~/`, `.`, `..`, absolute vs relative, path that merely *starts with* an allowed dir (`$ROOT-copy/x`) → outside allowed dir ⇒ blocked; inside ⇒ passed.
4. Stop-hook at the exact deadline boundary and with a missing/corrupt DEADLINE → wrap-up requested exactly once, no crash, hook inert when ACTIVE missing.
5. Time oracle with no network (curl fails) → falls back to system clock, marks `unverified`, never fabricates a verified internet reading.

---

### Task 1: Scaffold — repo layout, test harness for scripts

**Files:**
- Create: `.gitignore`, `pyproject.toml` (pytest dev only), `tests/conftest.py`, `tests/test_smoke.py`, `README.md` (one line stub)
- Create dirs: `scripts/`, `skills/`, `harness/`, `templates/`, `tests/`
- Modify: — (add tests later)

**Interfaces:**
- Produces: `run_script(script: Path, args: list[str], stdin: str = "", cwd: Path | None = None, env: dict | None = None) -> CompletedProcess` in `tests/conftest.py` — the single helper every script test uses: runs `bash <script> <args>` with `stdin`, captured env/cwd, returns the result. `SCRIPTS: Path` fixture pointing at `scripts/`.

- [x] **Step 1: Write the failing test**

```python
def test_conftest_run_script_runs_bash(tmp_path):
    out = run_script(SCRIPTS / "does-not-exist-yet.sh", [], cwd=tmp_path)
    assert out.returncode == 127
```

- [x] **Step 2: Run it to verify it fails**

Run: `uv run pytest tests/test_smoke.py -v` (from `night-work/`; `uv init` + `uv add --dev pytest` first if needed)
Expected: FAIL — `run_script` undefined (and CAVEAT: returncode may be 1 if bash reports missing file differently; assert `!= 0`).

- [x] **Step 3: Implement `tests/conftest.py`** — `run_script` via `subprocess.run(["bash", str(script), *args], input=stdin, text=True, capture_output=True, cwd=cwd, env={**os.environ, **(env or {})})` plus `pytest.fixture` `scripts` → `SCRIPTS` path. Create `.gitignore` (`__pycache__/`, `.pytest_cache/`, `.venv/`, `.night-work/` under repo? NO — `.night-work` is runtime state inside the *target* repo; ignore only dev clutter), stub `README.md`.

- [x] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/ -v` · Expected: PASS (1 passed)

- [x] **Step 5: Commit**

```bash
git add .gitignore pyproject.toml README.md tests/ && git commit -m "chore: scaffold script-test harness"
```

---

### Task 2: `scripts/guard-bash.sh` — command guard

**Files:**
- Create: `scripts/guard-bash.sh`
- Test: `tests/test_guard_bash.py`

**Interfaces:**
- Consumes: hook JSON on stdin: `{"tool_name":"Bash","tool_input":{"command":"…"}}` under a `command` key (Claude Code hook JSON; `matcher: Bash` entry feeds it).
- Produces: exit 0 = allow, exit 2 = block (with one-line reason on stderr). Reads optional env `NIGHT_WORK_BRANCH_PREFIX` (default `night-work`).
- Blocklist (grep -E, each pattern matched against the command text):
  - `rm -rf` / `rm -fr` against `/`, `~`, `$HOME`, `/*` (i.e. `rm -rf /`, `rm -rf ~`)
  - `sudo`, `mkfs`, `dd of=/dev/`, `chmod 777`, `chmod -R 777`, `curl|bash` / `curl|sh` / `wget|sh` (pipe or `-o - |`), bare `eval`
  - `git push` where target ref is not `night-work/*` **or** any `--force`/`-f`/`--delete` (allow `git push origin night-work/x`) — parse the push args; pushes with no ref args are allowed (they push current branch — too risky? NO: a push with no refs could push `main`; require an explicit `night-work/` ref, so pushes without ref args are BLOCKED)
  - package installs: `pip install`, `npm install <pkg>`, `pnpm add`, `yarn add`, `dotnet add package`, `cargo add`
  - `git merge`, `git rebase`, `git reset --hard`, `git push --force`
- jq-optional: if `jq` exists use it to extract `tool_input.command`; else `python3 -c` json parse of stdin; if BOTH parsing and direct grep on full stdin find no command text, BLOCK (fail closed).
- Script exits 0 silently when input cannot be parsed as JSON at all (some hook events send non-JSON) — NO: fail closed per constraint. If stdin is not valid JSON with a command, exit 2.

- [x] **Step 1: Write the failing tests** (`tests/test_guard_bash.py`)
  - `test_allows_harmless_command` (stdin `{"tool_input":{"command":"ls -la"}}` → 0)
  - `test_blocks_rm_rf_root` (`rm -rf /` → 2)
  - `test_blocks_rm_rf_home` (`rm -rf ~` → 2)
  - `test_blocks_sudo_and_chmod777`
  - `test_blocks_curl_pipe_bash`
  - `test_blocks_pip_install` and `test_blocks_npm_install_pkg`
  - `test_blocks_force_push` (`git push --force origin main` → 2)
  - `test_blocks_push_to_main` (`git push origin main` → 2)
  - `test_allows_push_to_night_work_branch` (`git push origin night-work/2026-12-14` → 0)
  - `test_blocks_push_without_explicit_ref` (`git push origin` → 2)
  - `test_blocks_merge_and_rebase`
  - `test_fail_closed_on_invalid_json` (stdin `not json` → 2)
  - `test_works_without_jq` (env with `PATH` stripped of jq: run with `env {PATH: str(Path('/nonexistent'))}` after copying? simpler: alias jq to a failing script via `PATH` prefix dir containing a fake `jq` that exits 1 — assert still blocks/allows identically; or skip if jq absent locally and note)
- [x] **Step 2: Run tests to verify they fail**
  Run: `uv run pytest tests/test_guard_bash.py -v` · Expected: FAIL (script missing → run_script returns non-zero; use `not in (0,)`-style asserts: rework asserts so absence of script fails the *allow* tests)
- [x] **Step 3: Implement `scripts/guard-bash.sh`**
  - Parse stdin (jq if present, else python3). Extract `command`.
  - Match blocklist with `grep -Eq` per pattern; block = `echo "BLOCKED: <reason>" >&2; exit 2`.
  - Push rule: `git push` present → extract refs args; require ≥1 ref starting `night-work/`, forbid `--force|-f|--delete`; no refs ⇒ block.
- [x] **Step 4: Run tests to verify they pass**
  Run: `uv run pytest tests/test_guard_bash.py -v` · Expected: PASS (all)
- [x] **Step 5: Commit** — `feat(guards): bash command guard`

---

### Task 3: `scripts/guard-write.sh` — path guard

**Files:**
- Create: `scripts/guard-write.sh`
- Test: `tests/test_guard_write.py`

**Interfaces:**
- Consumes: hook JSON on stdin with `tool_input.file_path` and/or `tool_input.path` (Write/Edit/MultiEdit/NotebookEdit); env `NIGHT_WORK_ROOT` (repo root; default: current working directory of the hook — use `PWD`); allowlist file `.night-work/allowlist` (one repo-relative path or dir per line).
- Produces: exit 0 = allowed, exit 2 = blocked. With NO allowlist file → everything inside repo root allowed, outside blocked (project guard); allowlist present → paths outside the union of (repo root ∩ allowlist) blocked.
- Behavior: normalize candidate path: expand `~`, resolve `.`/`..`, absolutize against NIGHT_WORK_ROOT when relative, compare against (a) repo root and (b) each allowlist entry resolved the same way — the comparison is directory-aware: `/root/x` does not match `/root-x`, and `/root/x/y` IS inside `/root/x`.

- [x] **Step 1: Write the failing tests** (`tests/test_guard_write.py`, each with a tmp repo root and `NIGHT_WORK_ROOT` set)
  - `test_allows_write_inside_repo_root` (no allowlist; path `/tmp/repo/src/a.py` → 0)
  - `test_blocks_write_outside_repo` (path `/elsewhere/x` → 2)
  - `test_blocks_tilde_outside` (`~/evil` → 2)
  - `test_blocks_dotdot_escape` (`/tmp/repo/sub/../../outside/x` → 2)
  - `test_blocks_sibling_prefix_sneak` (`/tmp/repo-copy/a.py` → 2)
  - `test_allows_write_inside_allowed_dir` (allowlist `src/`; path `/tmp/repo/src/a.py` → 0)
  - `test_blocks_write_outside_allowlist` (allowlist `src/`; path `/tmp/repo/tests/a.py` → 2)
  - `test_fail_closed_on_missing_path_key` (`{"tool_name":"Write","tool_input":{}}` → 2)
- [x] **Step 2: Run tests to verify they fail** — Expected: FAIL
- [x] **Step 3: Implement `scripts/guard-write.sh`** — python3 stdlib helper inline (or `guard-write.py` called by the .sh wrapper; simpler: make `guard-write.py` the script — hooks run any executable — but sibling uses .sh; keep `.sh` wrapper exec'ing `python3 guard-write.py` in same dir). Normalization + containment logic per Interfaces.
- [x] **Step 4: Run tests to verify they pass** — Expected: PASS
- [x] **Step 5: Commit** — `feat(guards): write path guard with allowlist`

---

### Task 4: `scripts/heartbeat.sh`, `scripts/stop-hook.py`, `scripts/oracle-time.sh`

**Files:**
- Create: `scripts/heartbeat.sh`, `scripts/stop-hook.py`, `scripts/oracle-time.sh`
- Test: `tests/test_heartbeat.py`, `tests/test_stop_hook.py`, `tests/test_oracle_time.py`

**Interfaces:**
- `heartbeat.sh`: touches `.night-work/heartbeat` with `date -u +%Y-%m-%dT%H:%M:%SZ`; exit 0. If `.night-work` missing → create it? NO (inert outside active runs): if `.night-work/ACTIVE` absent → exit 0 without writing.
- `stop-hook.py`: stdin hook JSON `{"stop_hook_active":true}` optional; reads `.night-work/ACTIVE`, `.night-work/DEADLINE` (epoch int + ISO). Behavior: no ACTIVE → print `{"hookSpecificOutput":{"hookEventName":"Stop","decision":"continue","reason":"no active night shift"}}` exit 0. ACTIVE and now < deadline → continue with reason "keep working". now ≥ deadline → decision continue ONCE with reason "wrap-up requested" and delete a `.night-work/WRAPUP_REQUESTED` marker logic: a file `.night-work/wrap-requested` written on first wrap-up; subsequent calls before deadline+30min → decision "stop" so the model can end cleanly? i-want-to-sleep's model: at deadline ask to wrap up once, then let go (allow stop). Implement: deadline reached → print decision `continue` with reason `WRAP UP NOW: finish current item, write result.md, delete ACTIVE` and write `.night-work/wrap-requested`; if wrap-requested exists and ACTIVE still present after 15 min grace → decision `stop` reason `wrap-up overdue`; ACTIVE deleted → inert. Missing/corrupt DEADLINE → treat as wrapped (decision continue, reason "no deadline — wrap up when asked"?) NO: corrupt DEADLINE with ACTIVE present → decision `stop` + reason `corrupt deadline file — wrap up now` (fail safe).
- `oracle-time.sh`: tries `curl -fsS --max-time 10 https://worldtimeapi.org/api/ip` then fallback `https://timeapi.io/api/Time/current/zone?timeZone=UTC`; parses `datetime`/`dateTime` + `timezone`/`timeZone` via python3; cross-checks against `date -u`; prints one line: `<epoch> <ISO-utc> <tzname> verified|unverified`; exit 0 when any source answered (offset >300s → `unverified`), exit 1 when all sources fail (after printing `<epoch> <ISO-utc> system unverified`).

- [x] **Step 1: Write the failing tests** (tmp `.night-work` fixtures; `run_script` with `env` for `ACTIVE`-sensitive paths — use `cwd=tmp_path` so `.night-work` resolves under it)
  - heartbeat: `test_heartbeat_inert_without_active` (no ACTIVE → no heartbeat file created); `test_heartbeat_writes_on_active_run` (ACTIVE present → file exists, content matches ISO regex)
  - oracle: `test_oracle_offline_falls_back_unverified` (PATH pointing at empty dir + `NIGHT_WORK_ORACLE_DISABLED=1`? simpler: env `CURL_BIN` override? Make oracle accept `NIGHT_WORK_CURL` env (default `curl`); test sets it to a script that exits 1 → exit code 1, output ends `unverified`); `test_oracle_parses_worldtimeapi` (fake curl script printing canned worldtimeapi JSON → exit 0, `verified`, correct epoch); `test_oracle_parses_timeapi_fallback` (primary fake curl fails, fallback prints timeapi JSON → exit 0); `test_oracle_flags_large_local_offset` (fake curl prints a datetime 10 min off from real `date -u` — compute from real now → `unverified`, exit 0)
  - stop-hook: run with `python3 scripts/stop-hook.py` directly.
    - `test_stop_inert_without_active` (no ACTIVE → decision continue, no wrap file)
    - `test_stop_continues_before_deadline`
    - `test_stop_wraps_up_at_deadline` (DEADLINE = now-1 → decision continue + reason contains WRAP UP + wrap-requested created)
    - `test_stop_lets_go_after_grace` (wrap-requested exists, now > deadline+15min → decision stop)
    - `test_stop_corrupt_deadline_fails_safe` (DEADLINE garbage → decision stop)
- [x] **Step 2: Run tests to verify they fail** — Expected: FAIL
- [x] **Step 3: Implement** the three scripts. stop-hook output JSON per Claude Stop hook contract; `--json` flag not needed.
- [x] **Step 4: Run tests to verify they pass** — Expected: PASS
- [x] **Step 5: Commit** — `feat(liveness): heartbeat, stop-hook deadline, time oracle`

---

### Task 5: `scripts/watchdog.sh` + `bin/nightwork` launcher (keep-awake)

**Files:**
- Create: `scripts/watchdog.sh`, `bin/nightwork`, `scripts/keep-awake.sh`
- Test: `tests/test_watchdog.py` (limited: watchdog logic is a loop; test the *age check function* — extract `age_seconds` computation? keep watchdog minimal: implemented as a single loop with configurable `NIGHT_WORK_QUIET_MIN`; test the `tmux`? NO. Test what is testable: `keep-awake.sh --check` prints the platform keep-awake command choice; and watchdog with `NIGHT_WORK_WATCHDOG_DRYRUN=1` runs one iteration and exits with marker state.)

**Interfaces:**
- `keep-awake.sh`: `--start|--stop|--check`; macOS `caffeinate -dimsu` (background), Linux `systemd-inhibit`, Windows (Git Bash) `powercfg /change standby-timeout-ac 0` etc. — via `uname` detection; `--check` prints platform, exit 0.
- `watchdog.sh`: loop: if `.night-work/ACTIVE` exists and heartbeat older than `NIGHT_WORK_QUIET_MIN` (default 30) minutes → echo timestamp to `.night-work/STALLED` every check; optional `NIGHT_WORK_WATCHDOG_KILL=1` → also `pkill -f` the agent (`claude`/`codex` from `NIGHT_WORK_AGENT` env, default `claude`); `NIGHT_WORK_WATCHDOG_DRYRUN=1` → run exactly one check and exit (for tests). Sleep interval `NIGHT_WORK_WATCHDOG_INTERVAL` default 60.
- `bin/nightwork`: launcher: `nightwork [agent]` → run keep-awake start, start agent (`NIGHT_WORK_AGENT` default claude, else codex/opencode/omp/pi), on exit keep-awake stop + write `.night-work/INCOMPLETE.md` if `.night-work/ACTIVE` still present (run died before wrap-up).

- [x] **Step 1: Write failing tests**
  - `test_keep_awake_check_reports_platform` (exit 0, prints one of darwin/linux/windows)
  - `test_watchdog_dryrun_no_active_is_quiet` (no ACTIVE → exit 0, no STALLED created)
  - `test_watchdog_dryrun_stalls_on_stale_heartbeat` (ACTIVE + heartbeat 40 min old (mtime), `NIGHT_WORK_QUIET_MIN=30`, DRYRUN=1 → STALLED exists, exit 0)
- [x] **Step 2: Run to verify fail** — Expected: FAIL
- [x] **Step 3: Implement** scripts per Interfaces. `bin/nightwork` chmod +x.
- [x] **Step 4: Run to verify pass** — Expected: PASS
- [x] **Step 5: Commit** — `feat(runtime): watchdog + keep-awake launcher`

---

### Task 6: Skill — planner (`skills/night-work-plan/SKILL.md`) + contract template

**Files:**
- Create: `skills/night-work-plan/SKILL.md`, `templates/contract.md`, `templates/ledger.md`
- Modify: — (no tests: instruction content; gated by final review instead)

**Interfaces:**
- SKILL.md defines invocation `/night-work "goal"` and the PLAN procedure:
  1. Resolve state: load `night-work.yaml` (schedule, timezone, budget, tracker path, scope dirs, require_env).
  2. Verify time via `scripts/oracle-time.sh` — never the local clock.
  3. Compute mode + gap: `interactive` if now inside schedule windows, else `autonomous`; gap = complement; write planned DEADLINE (epoch+ISO) into proposed contract.
  4. Read goal: extract row refs (`row 14`, `rows 14 and 22`, `R-014`) and sources (PDF/DOCX paths, modules); ingest documents with the harness's native tools; CSV-fallback instruction for xlsx when native ingestion is missing (python3 `zipfile`+`xml` one-liner given in skill).
  5. Build contract from `templates/contract.md`: numbered items T-001…, each with: title, acceptance checks (deterministic shell commands, testable), allowed dirs; scope rules: never touch files outside allowed dirs + config.scope_dirs; overlapping items sequenced.
  6. Feasibility gate: budget check (items × per-item allowance ≤ nightly cap), `require_env` vars present? missing → parked question; unresolvable row refs → parked question. Ask ALL questions at once, amending contract on answers.
  7. Write `.night-work/contract.md`, `.night-work/allowlist`, `.night-work/DEADLINE`, `.night-work/ledger.md`, set `.night-work/ACTIVE`, then hand off to runner skill.
- Contract template: fixed sections: Goal, Deadline+mode, Sources (with derived REQ-IDs the model extracts from PDFs and records), Items table (ref/title/acceptance/allowed-dirs), Scope rules, Budget (caps + per-item), Checkpoints by time, Append-only log.

- [x] **Step 1: Write `templates/contract.md` and `templates/ledger.md`** from the Interfaces spec.
- [x] **Step 2: Write `skills/night-work-plan/SKILL.md`** — full procedure, referencing exact script paths and file names above. Keep the skill self-contained (an LLM reading only this file + the templates can run the whole plan phase).
- [x] **Step 3: Verify by reading** — re-read the three files; check every referenced path exists (scripts, template names); check step 6's question-batching is explicit; check CSV-fallback present.
- [x] **Step 4: Commit** — `feat(skill): planner + contract/ledger templates`

---

### Task 7: Skill — runner (`skills/night-work-run/SKILL.md`) incl. budget/report/ledger procedures

**Files:**
- Create: `skills/night-work-run/SKILL.md`, `skills/night-work-wake/SKILL.md`
- Test: `tests/test_skill_contracts.py` — verifies the skills reference only existing scripts/templates and that contract template sections match what skill prose requires (string-level checks; gates doc/code drift).

**Interfaces:**
- Runner procedure (invoked by the planner skill at handoff, and by the Stop hook at every turn end):
  1. Re-read `.night-work/contract.md` at every turn start / after compaction (external memory) — continue at the first unchecked item; checkpoints by DEADLINE time; never proceed past a checkpoint without adjusting the plan and logging the trim.
  2. Item loop: pick next item; only touch its allowed dirs (+ config.scope_dirs); run acceptance before commit; commit per item `T-<id>: <message>` (and `REQ-<n>` for requirements-derived work); never commit outside the `night-work/` branch; push allowed only to `night-work/*`.
  3. Budget pacing: per-item allowance = nightly tokens ÷ max(items, 2) (from contract); if actual spend > 1.5× allowance and item < 80% done → defer item, log in ledger.md, move on; if nightly cap reached → wrap up now. Track spend via the harness's built-in usage reporting (/cost, usage API) and record cumulative tokens in the contract's log section each commit.
  4. Guard interactions: a blocked command → write what+why to `.night-work/blocked.log` (guards append reason to stderr; the model reads it), find the safe alternative, never retry the same blocked command.
  5. Stuck/conflict: requirement contradicts repo → NEVER force, never silently skip: park question in ledger.md, mark item blocked in contract, move to next item, mention in report.
  6. Deadline / wake: at WRAP UP (see stop-hook): finish or park current item (commit as `[WIP]` if unfinished), run test audit (diff tests since shift start: deleted/weakened/skipped — instructions for the commands), write `result.md` (goal → achieved/partial/failed per item with commit hashes and command output evidence; blocked-attempts summary; budget spent; time-source; decisions needed; ledger summary), post the report in chat, delete `.night-work/ACTIVE`, exit.
  7. `wake` skill: `/night-work:wake` = wrap-up now (finish current item first); `wake now` = commit in-progress as `[WIP-STOPPED]` then wrap-up.
- Ledger rules (both skills): append-only; parked questions never asked twice; deferred items = first pick next run.

- [x] **Step 1: Write failing test** `tests/test_skill_contracts.py`: every `scripts/…` and `templates/…` path referenced in the two SKILL.md files exists on disk; contract template has sections: Goal, Deadline, Sources, Items, Scope rules, Budget, Checkpoints; runner skill mentions `result.md` + `.night-work/blocked.log` + `ACTIVE`.
- [x] **Step 2: Run to verify it fails** — Expected: FAIL (skills don't exist yet)
- [x] **Step 3: Write `skills/night-work-run/SKILL.md` and `skills/night-work-wake/SKILL.md`** per Interfaces.
- [x] **Step 4: Run tests to verify they pass** — Expected: PASS
- [x] **Step 5: Commit** — `feat(skill): runner + wake`

---

### Task 8: Harness packaging — Claude Code plugin + Codex plugin (dual manifest), hooks wiring, installer

**Files:**
- Create: `harness/claude/.claude-plugin/marketplace.json`, `harness/claude/plugin.json`, `harness/claude/hooks.json` (Stop ×2, PreToolUse Bash, PreToolUse Write|Edit|MultiEdit|NotebookEdit, PostToolUse heartbeat, SessionStart compact re-read), `harness/codex/.codex-plugin/plugin.json`, `install.sh`, `night-work.yaml.example`
- Test: `tests/test_manifests.py` — JSON validity + hooks point to existing script paths relative to the plugin root; both manifests register the same script names.

**Interfaces:**
- hooks.json entries: PreToolUse matchers `Bash` → `scripts/guard-bash.sh`, `Write|Edit|MultiEdit|NotebookEdit` → `scripts/guard-write.sh`; PostToolUse matcher `.*` → `scripts/heartbeat.sh`; Stop → `python3 scripts/stop-hook.py`; SessionStart matcher `compact` → instruction to re-read the contract (can be a tiny `scripts/reread.sh` printing the reminder). Scripts referenced with paths relative to the plugin directory (Claude Code resolves relative to plugin root; document this).
- `.codex-plugin/plugin.json` mirrors the same hooks (Codex supports the same hook event set per i-want-to-sleep precedent).
- `install.sh`: `claude plugin marketplace add <repo-url>` etc. per README, or a `--local` copy into `~/.claude/plugins`-equivalent; keep it a thin script that prints the manual commands + optionally performs the local copy.

- [x] **Step 1: Write failing test** `tests/test_manifests.py` per Interfaces (parse JSON via python stdlib; check hook command basenames exist under plugin root).
- [x] **Step 2: Run to verify it fails** — Expected: FAIL
- [x] **Step 3: Implement** manifests + `night-work.yaml.example` (schedule 14:00-23:30 mon-fri commented, timezone, budget, tracker, scope) + `install.sh`.
- [x] **Step 4: Run to verify they pass** — Expected: PASS
- [x] **Step 5: Commit** — `feat(harness): claude + codex plugin manifests`

---

### Task 9: README, full verification, fresh review, push

**Files:**
- Modify: `README.md` (full: what/why, install, `/night-work "goal"` usage, architecture table, state files, safety model, compatibility, dev/test instructions)
- Modify: `docs/ideas/night-work.md` (mark status approved→implemented-v1 where accurate; keep as spec)

**Interfaces:**
- none (docs)

- [x] **Step 1: Write the README** per file list (use the one-pager's language, keep terse).
- [x] **Step 2: Full verification**

Run: `uv run pytest tests/ -v`
Expected: ALL PASS

- [x] **Step 3: Fresh review** — dispatch one fresh `reviewer` agent on the whole branch (skill: requesting-code-review) with the plan + one-pager; fix what it finds; re-run tests if code changed.
- [x] **Step 4: Commit** — `docs: v1 readme + plan status`
- [x] **Step 5: Push**

```bash
git push origin main
```