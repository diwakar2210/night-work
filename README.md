# night-work

**Give any agent CLI a goal at night; wake up to it done — exactly as specified.**

Type `/night-work:plan "complete rows 14 and 22 and report back"`. The skill plans a
contract from your tracker and requirements (Excel, PDFs — read by the agent
itself), asks every question upfront, then runs the work in the gap of your
schedule, guarded, budgeted, and verified. You wake up to one commit per item,
a `result.md` mapping every item to its evidence, and the list of what it
needed from you.

## The idea

Autonomous work fails three ways: the agent **drifts** off the spec, **stalls**
into a loop, or **burns** tokens until someone notices. The three repos this
was fused from each solved a subset. Night-Work resolves the contract first
and makes everything else enforce it:

| Failure | Mechanism |
|---|---|
| Drift | Contract items with shell-checkable acceptance; scope allowlist enforced by the write guard; git evidence, not the model's claims |
| Stalls | Stop hook keeps the turn going until the deadline; heartbeat liveness; stall detection → park, never force |
| Burn | Per-item token allowances + nightly caps; mid-night re-planning, not silent death |

## Quick start

**Prerequisites:** git, bash (Git Bash on Windows, macOS, Linux), `curl`, and a
python3 that actually executes (our scripts probe for one — see *known traps*).

```bash
# Claude Code
claude plugin marketplace add https://github.com/diwakar2210/night-work
claude plugin install night-work@night-work --scope user
claude --dangerously-skip-permissions      # hooks still guard everything

# Codex
codex plugin marketplace add https://github.com/diwakar2210/night-work
codex plugin add night-work@night-work
codex --yolo                               # then /hooks → trust night-work
```

**Once per project**, declare where your tracker lives (absolute path) plus
schedule/timezone/budget — the Init skill writes `night-work.yaml`:

```
/night-work:night-work-init
```

Then, in a session that already has your project open:

```
/night-work:plan "complete rows 14 and 22 and report back"
```
(On Codex: `$plan "complete rows 14 and 22 and report back"`.)

The plan phase (~2 min, with you present) asks every open question, checks
feasibility against the night budget, and writes `.night-work/contract.md`.
Approve it, walk away; the shift starts at the gap's start (your schedule's
complement) and writes `result.md` before you sit back down.

Asking is interactive: the agent asks through the harness's question UI —
Claude `AskUserQuestion`, opencode `question`, pi/omp the `night_work_ask`
tool our extensions register, Codex its input tool — falling back to a
numbered chat list only when no interactive tool exists.

- **Branch prefix** is a guard constant: pushes must land on `night-work/*`.
  A custom `branch_prefix` in yaml only works if `NIGHT_WORK_BRANCH_PREFIX`
  is also set for the hooks environment — v1 answer: keep `night-work`.

Keeps the machine awake while you don't:

```bash
nightwork          # bin/nightwork — keep-awake + agent + INCOMPLETE marker
nightwork codex    # pick your CLI
```

## How it works

```
invoke "/night-work <goal>"
  → oracle-time: internet time, cross-checked (local clock is not trusted)
  → plan: resolve goal → sources (tracker rows, PDFs, modules) → contract
          feasibility gate: questions, budget, missing secrets
  → run:  loop per item — allowed dirs only, acceptance must pass, commit
          (T-001, REQ-01…), budget pacing, checkpoints by verified time
  → wrap: at the deadline (or $wake): test audit + result.md + report
```

**Telling time:** deadlines are computed from internet time
(`worldtimeapi.org`, `timeapi.io` fallback), cross-checked against the system
clock. If the sources disagree or none answer, the run is marked *unverified*
and the skill degrades to interactive mode instead of guessing your sleep
cycle. Offline runs are marked, never faked.

**Schedule:** `night-work.yaml` says when *you* code (e.g. `mon-fri
14:00-23:30`); the agent owns the complement. Deadline = your next coding
start. Small gaps (< 30 min) are skipped.

**What the scripts own vs the model owns.** Everything interpretive — reading
the tracker/PDFs, planning, budgeting, the ledger, the report, the test
audit — is SKILL.md instruction (the agent is good at that). A thin
deterministic layer owns only what an LLM cannot audit itself:

| Script | Job |
|---|---|
| `guard-bash.sh` | blocks dangerous commands, force-push, installs, merges |
| `guard-write.sh` | blocks writes outside the contract allowlist (even inside the repo) |
| `stop-hook.py` (+`.sh`) | keeps the turn going until the deadline; wrap-up once; fail-safe on corrupt state |
| `oracle-time.sh` | internet time + cross-check; `unverified` on disagreement |
| `heartbeat.sh` | liveness marker for the watchdog |
| `watchdog.sh` | alerts (optionally kills) a stalled shift |
| `keep-awake.sh` / `bin/nightwork` | wake-lock; INCOMPLETE marker if a session dies mid-shift |

State lives in `.night-work/` (contract, allowlist, DEADLINE, heartbeat,
blocked.log, ledger.md, result.md) — always writable, removed/ignored as you
please; the ledger persists **across** nights (parked questions are never
asked twice).

## Safety model

- Guards are pattern-based blocklists, tuned not to block normal commands.
  They are a net, not a vault: **protect `main` server-side**; branch
  isolation + review is the real safety net.
- Push allowed only to `night-work/*`, never force/delete. No merges, no
  installs, no rewrites — unattended, nothing gets installed at night.
- A requirement contradicting the repo is never forced and never silently
  skipped: parked question + BLOCKED item + report entry.
- Never persist `bypassPermissions` in project settings (it applies to every
  daytime session where guards are inert). Use the launch flag.

## Compatibility

| Harness | Status |
|---|---|
| Claude Code ≥ 2.1.139 | ✅ ships it (plugin + hooks) |
| Codex CLI ≥ 0.122 | ✅ ships it (same scripts, trust hooks once) |
| oh-my-pi (omp) | ✅ extension skin (`plugins/omp/`) |
| pi | ✅ extension skin (`plugins/pi/`) |
| opencode | ✅ plugin skin (`plugins/opencode/.opencode/plugins/`) |

## Known traps (found the hard way, in this repo's own commits)

- **Windows PATH lies twice over:** `bash` on PATH can be the WSL shim (can't
  open Windows paths) and `python3` can be the WindowsApps ghost (exists,
  executes nothing). Development tests resolve Git Bash explicitly; shipped
  scripts *probe* for a python that actually runs.
- **CRLF kills `.sh`.** `.gitattributes` pins LF.
- **Windows-style paths in env** (`C:\…`) mangle inside bash. Scripts that
  read `NIGHT_WORK_*` normalize backslashes.

## Development

```bash
uv sync                  # pytest via uv; nothing else needed
uv run pytest            # 61 tests across guards, hooks, oracle, manifests
```

## Credits & docs

Spec: `docs/ideas/night-work.md`. Plan: `docs/superpowers/plans/2026-12-14-night-work-v1-core.md`.
Fused from `i-want-to-sleep`, `NightShift` (24x7), and `owloop` — the
deterministic-verification, guard, and runbook ideas respectively; the
skill-first architecture is i-want-to-sleep's shape, deliberately not a
server.

Status: v1+skins (Claude Code, Codex, omp, pi, opencode). The morning
report is one canonical format everywhere (`templates/report.md` →
`result.md` + rendered `result.html`). v2 recorded in the spec: multi-worker
with per-worker repos/PRs, report push notifications, requirements-PDF
diffing.
