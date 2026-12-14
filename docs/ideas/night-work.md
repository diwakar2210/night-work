# night-work — Idea One-Pager

- Date: 2026-12-14
- Status: v1 core implemented (Claude Code + Codex skins) — 2026-12-14; omp/pi/opencode skins scheduled next
- Working name: `night-work` (brand open)
- Context: internal product for Sdaemon's company. Inspired by three sibling projects in this workspace: `i-want-to-sleep`, `NightShift` (+24x7), `owloop`. None of them covers all five target harnesses or pins work to a tracker/requirements source of truth.

---

## Problem Statement

**How might we hand any coding-agent CLI a goal at night and wake up to it achieved — exactly as specified — without the agent drifting, stalling, or burning unbudgeted tokens?**

## Who it's for / success criteria

- The user (and company) run Claude Code, Codex, oh-my-pi (omp), pi, and opencode, and work from trackers (Excel today) and requirement PDFs.
- Success: every morning, the report maps each requested item → commit → evidence. The agent never touches a file its contract didn't allow. No question is asked twice across nights. Token spend is planned, paced, and capped.

---

## The Core Loop

```
invoke: /night-work <goal>            (any of the 5 harnesses)
  → plan: resolve goal → sources (tracker rows, PDFs, modules) → contract
          feasibility gate + parked questions → user approves (daytime)
  → run:  within the schedule gap (user's off-hours), internet-time oracle
  → loop: implement item → verify acceptance → commit (scoped, budget-paced)
  → wrap: before user's next coding start: report from git evidence
```

```mermaid
flowchart LR
    A["/night-work plan &lt;goal&gt;<br/>daytime, 2 min"] --> B["Resolve sources<br/>tracker rows · PDFs · modules"]
    B --> C["Contract: numbered items<br/>+ acceptance checks"]
    C --> D{"Feasible<br/>tonight?"}
    D -- yes --> E["Amend with answers<br/>→ user approves"]
    D -- no --> F["Parked questions /<br/>trimmed scope → approve"]
    E --> G["/night-work run<br/>starts silent at gap start"]
    G --> H["Guarded, budget-paced loop<br/>re-plan on drift"]
    H --> I["Report before wake-up<br/>row → commit → evidence"]
    F --> E
```

## Invocation & sources

- Goal is free text; the resolver pulls references out of it:
  - **Tracker rows** — "complete rows 14 and 22": row IDs resolved against the tracker.
  - **Tracker / PDF / DOCX** — read by the agent itself with its native document tools; the skill instructs a CSV-conversion fallback (python3 stdlib) for harnesses without xlsx support. Tracker is *state*, requirement PDFs are *sources of truth*.
  - The agent derives numbered IDs from PDFs (REQ-001…) at plan time and records them in the ledger for traceability.
  - **Modules/paths** — free-text references to code areas.
- Business rules derived from rows and files, numbered (T-001…), each with verifiable acceptance.

## Contract & enforcement

- **Numbered items** with shell-checkable acceptance criteria; items without a checkable "done" are flagged at the gate ("improve UX" → make it measurable or research-and-propose). (owloop rule)
- **Scope allowlist**: the file-set each item may touch; the write-guard blocks anything else — even inside the repo ("row 14 is auth; billing/pricing.ts is blocked").
- **Overlap sequencing**: rows touching overlapping files are serialized in the plan (parallelism is v2; the plan already knows which rows must never go to different workers).
- **Guards** (deterministic shell, no model): dangerous commands, writes outside scope, pushes outside the `night-work/*` branch, installs, forced/rebased history.
- **Conflict escape hatch**: a requirement that contradicts reality is never force-through and never silently dropped → parked question + safe state + report entry.
- **Stop-hook loop + stall detection**: the agent cannot end its turn while the night is active; no progress after N checks → stall warning → error-budget decision.

## Gate: plan → run, two phases

- `/night-work plan <goal>` — daytime, ~2 minutes. Output: draft contract, feasibility verdict ("row 14 needs the staging DB string; paste it and both rows land"), parked questions. User amends/approves.
- `/night-work run` — at gap start, runs silent. All decisions already made; asking is impossible anyway.
- No-goal repo mode: `/night-work` alone scans TODOs, failing tests, lint debt and *proposes* the night's contract.

## Schedule & the oracle

- The agent fills the **complement of the user's coding hours** (config: `schedule: mon-fri 14:00-23:30`, per-day overrides, timezone IANA).
- **Internet-time oracle**: worldtimeapi primary, fallback source, cross-checked against the system clock. Deadline = user's next coding start, computed from verified time. System clock never decides the phase.
- Offline/no consensus → report marks time source *unverified*, skill degrades to interactive mode instead of guessing.
- **Pace checkpoints** by verified time ("T-014 by 04:00, tests green by 06:00, report drafted by 08:00"). Behind schedule → trims tail, says which items were cut and why.

## Budget pacing

- Token/cost allowances **per item**, ceiling **per night**; config or invocation (`max $5 / 200k tokens`).
- Mid-night re-plan when an item burns more than planned (finish critical path, defer the rest, report it) — never a silent 3 AM death, never a rushed 1:30 PM finish.
- Usage-limit pause/resume (24x7's reset-wait pattern).

## Verification & report

- Commits carry requirement IDs (`T-014: …`). The morning report is **generated from git** (log + diffstat per ID) — a row cannot be claimed done without a commit touching its allowed files.
- Per-item: acceptance commands, before/after test comparison, test audit (deleted/weakened/skipped tests).
- Report: goal → achieved/partial/failed, each with evidence; blocked-by-guard log; deferred/cut list; parked questions; cost spent; time-source verification.
- Each item is an independent commit → keep / revert per row.

## Night ledger (across runs)

- `.night-work/` persists: parked questions (never asked twice), deferred rows, last night's traceability, requirement-PDF version.
- Resume: a multi-night goal continues the next gap, inheriting everything.

## Harness surface (the 5 skins)

No core to port — one skills+scripts plugin folder, five skins (same scripts behind each harness's hook surface):

| Harness | Skin |
|---|---|
| Claude Code | plugin/skill + hooks (Stop, PreToolUse, PostToolUse, SessionStart) |
| Codex | plugin + hooks (same scripts) |
| oh-my-pi (omp) | skill/hooks/extension |
| opencode | TS plugin with event hooks |
| pi | minimal/prompt-only fallback (contract + skill, no hooks) |

i-want-to-sleep's dual-manifest pattern (same scripts, different registrations) generalized.

---

## MVP Scope (v1)

1. One worker only (serial; overlap sequencing in plan).
2. Sources: Excel/PDF/DOCX ingested by the agent natively (fallback: instruction to convert xlsx→CSV with python3 stdlib). No parsing code in the product. Jira/GitHub later — also read by the agent.
3. Contract + feasibility gate + two-phase plan/run.
4. Guards + stop-loop + stall detection (Claude Code + Codex first; omp/opencode/pi after the core is proven).
5. Budget pacing per item / per night.
6. Git-evidence morning report + test audit.
7. Night ledger: parked questions, deferrals, resume.

## Not Doing (v1 — and why)

- **Multi-worker parallel dispatch** — later-phase; workers hinder each other on shared state. v2 shape already decided: each worker in its own repo/worktree, its own branch + PR, user merges and resolves conflicts; plan-time overlap detection tells which rows must not be split. (owloop worktree isolation generalized.)
- **Push notifications / phone report delivery** — trivial webhook add later.
- **Working during the user's coding hours** — by design; interactive mode exists but no autonomous coding while the human codes.
- **Interpretation of vague requirements** — the gate refuses: "make it measurable or it's research-and-propose."
- **Guessing answers to parked questions** — never. Ask, defer, or cut.

---

## Key Assumptions to Validate

- [ ] All five harnesses ingest xlsx/pdf/docx natively (fallback instruction exists; field-verify per harness on first run).
- [ ] The five harnesses honor the same hook surfaces (Claude/Codex first; omp/opencode/pi may need per-harness downgrades).
- [ ] Token pacing (per-item allowances) is predictable enough to re-plan mid-night without thrash.
- [ ] Internet-time APIs are reliable enough unattended (fallback chain + degradation path works).
- [ ] A single serial worker drains a realistic nightly backlog (a few rows) — measure on real repos.

## Open Questions

- Exact tracker schema conventions (adapt to the user's real sheet as first test input).
- Write-back to Excel (mark rows done) vs report-only — no parser shipped; write-back via the agent's own document tools if wanted. Report-only by default.
- End-of-night policy when an item is mid-flight: commit as `[WIP]` (default) vs park uncommitted.
- ~~Tech stack for the core~~ — resolved 2026-12-14: **there is no core**. The product is skills + minimal deterministic scripts (bash, python3 stdlib, curl; no pip deps, no server, runs on any laptop). TS only where a harness skin later demands it (omp/opencode).
- Naming/branding for the company product; MIT vs internal license.
- Where per-project config lives (`night-work.yaml` in the repo root) — assume yes.

## v2 Backlog (recorded, not started)

- Multi-worker: per-worker repo/worktree + branch + PR; conflict burden on the user by choice; plan-time overlap analysis prevents bad splits.
- Push notifications / morning report delivery outside the terminal.
- Tracker adapters: GitHub issues, Jira, Linear.
- `bonus: true` scored-bonus loop (i-want-to-sleep's Impact×Urgency ÷ Effort×Blast, independent small-model scoring).
- Requirements-PDF diffing across versions ("v2 dropped req-07 → rows 3, 9 contradict").

---

## Approach Notes (for the record)

Conversation traced the three siblings and fused: i-want-to-sleep's takeover/report mechanics, NightShift's runbook/guards/cost governor, owloop's fresh-context + deterministic verification. The decisive difference we chose: **the contract (from tracker/PDF/goal) is the source of truth, and everything deterministic — guards, git evidence, gates — enforces or verifies it**. The model's claims are never the evidence.

Architecture decision (2026-12-14): **skill-first, minimal-deterministic** — the LLM owns every interpretive step (reading Excel/PDF/DOCX, planning, budgeting, ledger, report, test audit) via SKILL.md instructions; the shipped scripts own only what an LLM cannot audit itself: command/write guards, heartbeat, stop-hook deadline, internet-time oracle, watchdog, keep-awake. No server, no parsers, no runtime install. i-want-to-sleep's plugin shape; owloop's Python core explicitly not followed.