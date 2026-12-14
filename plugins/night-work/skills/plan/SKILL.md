---
name: plan
description: Plan an off-hours coding shift from a goal + tracker/requirements sources. Invoke with /night-work:plan (Claude Code), $plan (Codex), or when the user says they are going to sleep / away and want work done. Produces the contract (.night-work/), asks every needed question up front, hands off to the run skill.
---

# Night-Work Plan

Turn a goal into a guarded, budgeted, schedule-bound off-hours shift. The
plan phase runs WITH the user present: ask everything now, so the run phase
never needs them.

## Step 0 — Context

Working directory = the project root. Config: `night-work.yaml` in the root
(optional; defaults below). Skills directory contains `../templates/` and
`../scripts/` relative to this skill's directory.

## Step 1 — Time, never the local clock

Run `${CLAUDE_PLUGIN_ROOT}/scripts/oracle-time.sh`. Output:
`<epoch> <ISO-utc> <tzname> verified|unverified` (exit 0 = internet source
answered, exit 1 = all failed → system fallback).

- Record the time source; `unverified` MUST be reported in the contract and
  in the morning report. Never claim verified time you did not get.
- If `unverified` (or exit 1): run now in **interactive mode** — ask rather
  than assume; do not start an autonomous overnight run on an unverified
  clock.

## Step 2 — Mode and window from the schedule

Load `night-work.yaml` (keys: `schedule` (day → "HH:MM-HH:MM", ranges
"mon-fri", or null = free day), `timezone`, `tracker`, `budget_tokens`,
`budget_usd`, `scope` (always-allowed dirs), `require_env` (env vars the
goal needs), `branch_prefix` (default `night-work`)):

- `interactive` = now inside a schedule window; `autonomous` = outside.
- Deadline = the START of the user's next schedule window (they code again
  from there). Compute it in the verified timezone. For interactive mode,
  the deadline may be the user's stated horizon instead.
- Maiden run defaults: schedule empty → whole day interactive (safe).

## Step 3 — Resolve the goal into sources

The goal is free text. The tracker FILE comes from `night-work.yaml`'s
`tracker:` key (declared with a complete absolute path by
`/night-work:night-work-init`). Absent from config → ask for the complete
path NOW, at the gate — never guess where a tracker lives.

- **Tracker row refs** — `row 14`, `rows 14 and 22`, `R-014` → those rows.
- **Document paths** — PDF/DOCX/XLSX paths mentioned → sources of truth.
- **Module/area names** — code areas the goal names.

Read documents with your native document tools. If the harness cannot read
`.xlsx`, convert it with python3 stdlib (zipfile + xml; the sheet cells live
in `xl/worksheets/sheet1.xml`): produce a CSV next to the tracker, never
modify the original. Same for any binary document: convert, do not edit.

## Step 4 — Ingest tracker, derive requirements

- List the tracker rows that are NOT done (status not in
  done/complete/completed/closed/shipped/cancelled).
- Rows that need a human decision (owner decision, missing info, blocked on
  someone) → these become **questions**, not work items. Work items are
  pure-code rows only.
- Requirement PDFs: extract numbered requirement IDs (REQ-01…) and record
  one line per ID in the contract's Sources section. These are the
  traceability anchors for commits and for the report.
- Load `.night-work/ledger.md` if it exists: previously parked questions are
  NEVER asked again (mark answered ones as resolved in the new contract).

## Step 5 — Build the contract

From `templates/contract.md`, fill in: goal verbatim, mode, deadline (epoch
+ ISO UTC), sources, items, budget, checkpoints.

Each item (T-001, T-002, …) from a tracker row or a goal fragment:

- **Title** — verbatim from the row/goal.
- **Acceptance** — shell commands that PROVE done (test command of the repo,
  a grep/lint/build check). No checkable acceptance → the item is not ready:
  make it a question ("row 22 says 'improve UX' — what measure of done?").
- **Allowed dirs** — config `scope` + dirs the row/goal names, plus dirs
  implied by the referenced module. Everything else is off-limits.
- **Ordering** — items that touch overlapping dirs are serialized next to
  each other (never thrash two overlapping items); otherwise priority order.

## Step 6 — Feasibility gate and questions (ALL of them, now)

Check:

- `require_env` vars present in `os.environ`? Missing → question.
- Unresolvable row refs (`row 14` does not exist) → question.
- Budget: per-item allowance = `budget_tokens ÷ max(items, 2)`; if items ×
  estimated cost exceed the nightly budget → say what will NOT fit and ask
  which items to drop.
- Feasibility verdict: state plainly what will be done by the deadline and
  what will not (missing credentials, third-party sign-off, scope too big).
  Ask the user to provide what is missing; amend the contract with answers.
- Repository state: must be a git repo; current HEAD (hash + branch) recorded
  as the base in `.night-work/BASE`; the working tree must be committed
  before the run.

Ask everything in ONE batch, then stop asking. Ask through the harness's
interactive question tool — Claude Code: `AskUserQuestion`; opencode:
`question`; pi/omp: `night_work_ask`; Codex: its input tool when exposed.
Batch all questions into one call; only when no interactive tool exists,
fall back to a numbered prose list and wait for typed answers. No answer
→ the item is parked (question into ledger.md), not guessed.

## Step 7 — Write state, hand off

Write (all under `.night-work/`, which is always writable — the guards know):

1. `contract.md` — the filled contract from Step 5
2. `allowlist` — one allowed dir per line (repo-relative), plus `scope` dirs
3. `DEADLINE` — `<epoch> <ISO-UTC>` on one line
4. `ledger.md` — create from template ONLY if absent (never overwrite;
   it is append-learned state: parked questions and deferrals persist)
5. `BASE` — two lines: line 1 the base **commit hash** (`git rev-parse HEAD`
   — the runner diffs the shift against it), line 2 the base branch name
   (the branch the morning merge request should target)
6. Create the branch: `git checkout -b <branch_prefix>/<date>`
   (forked from current HEAD, recorded in `BASE`)
7. `ACTIVE` — touch it LAST: the shift is now live

Then say: contract written, `<n>` items, deadline `<ISO UTC>`, open
questions answered/parked, budget `<n> tokens`. The user can now leave; the
run-phase skill takes over from the first turn of the shift.