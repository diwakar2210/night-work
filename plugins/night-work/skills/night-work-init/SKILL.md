---
name: night-work-init
description: Set up night-work for a project: declare the tracker file's complete (absolute) path, your coding schedule, timezone and budgets into night-work.yaml. Run once per project, before the first /night-work:plan. Invoke with /night-work:night-work-init (Claude Code) or $night-work-init (Codex). Internal setup skill — no shift starts from here.
---

# Night-Work Init

One-time, interactive setup. Produces `night-work.yaml` at the project root —
the file the plan phase reads. Run it once; re-run to change settings.

## Step 0 — Project root

`git rev-parse --show-toplevel` = the project root. If that is not a git
repo, stop: a shift needs git history to be safe.

## Step 1 — The tracker (the whole point)

Ask interactively when a question tool exists (Claude `AskUserQuestion`,
opencode `question`, pi/omp `night_work_ask`, Codex its input tool —
fall back to a numbered prose list). The tracker path is free text:
always allow a custom answer. Ask, verbatim in spirit:

> "Give me the **complete path** to your tracker file — absolute path, e.g.
> `C:/Users/you/work/acme/tracker.xlsx` or `/home/you/work/acme/tracker.xlsx`."

Rules — do not soften them:

- **Absolute only.** A relative path breaks the moment the agent starts from
  a different directory. If the user gives a relative path, resolve it
  against the project root yourself and show the resolved absolute path back
  for confirmation — never store the relative form.
- The file must EXIST. Check it (read tool / `test -f`). Missing → say so
  and ask again; never write a config pointing at nothing.
- Any format the agent can read natively (xlsx, csv, pdf, docx) is fine —
  the plan phase ingests it; init only records where it lives.
- Store the absolute path in `tracker:` exactly as confirmed, with forward
  slashes.

## Step 2 — Schedule and timezone

Ask: "When do YOU code? e.g. weekdays 14:00-23:30, weekends free."

- Parse into `schedule:` (day → "HH:MM-HH:MM", ranges, null = free day).
- Timezone: run `${CLAUDE_PLUGIN_ROOT}/scripts/oracle-time.sh`; on
  `verified` take its timezone. On `unverified`, ask the user for their IANA
  timezone (e.g. `Asia/Taipei`) — never guess one.

## Step 3 — Budgets and scope (defaults unless asked)

Write defaults, then offer to change them:

- `budget_tokens: 200000`, `budget_usd: 5`
- `scope`: ask which top-level dirs are always in-bounds (default: `src/`,
  `tests/` if they exist)
- `require_env`: ask which env vars/credentials the work needs
- `branch_prefix: night-work` (the guards hardcode this prefix — changing
  it requires `NIGHT_WORK_BRANCH_PREFIX` in the hooks environment; tell
  the user, don't silently honor it)

## Step 4 — Write and confirm

1. Write `<project root>/night-work.yaml` (structure in the repo's
   `night-work.yaml.example`). If one exists, preserve its comments/keys
   where sensible; otherwise create it.
2. Verify: re-read the file; resolve `tracker` with your tools and confirm
   the path still exists.
3. Print a summary: tracker path, schedule complement (the agent's window),
   timezone (+ how it was determined: verified/unverified), budget, scope,
   and the exact next command:

   ```
   /night-work:plan "<goal>"
   ```

Never start a shift from init. Init only declares where things live.