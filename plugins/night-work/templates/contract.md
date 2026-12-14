# Night-Work Contract — <run date>

> This file is the shift's source of truth. Re-read it at the start of every
> turn and after every context compaction. Continue at the first unchecked
> item / checkpoint. It is updated only by the plan phase and by item/wrap
> transitions — never rewrite history, append to the Log.

## Goal

<one sentence, verbatim from the user's invocation>

## Mode & Deadline

- Mode: `autonomous` | `interactive` (from oracle-time + schedule)
- Deadline (epoch): `<epoch>`
- Deadline (ISO UTC): `<ISO>`
- Time source: `verified` | `unverified` — `<worldtimeapi|timeapi|system>`

## Sources

- `<tracker path>` — tracker (state: which rows are done)
- `<requirements PDF path>` — requirements (source of truth); derived IDs:
  - `REQ-01` — <one-line summary>
  - `REQ-02` — <one-line summary>
- `<other docs>` — as referenced by the goal

## Items

| Ref | Title | Acceptance (shell-checkable) | Allowed dirs |
|-----|-------|------------------------------|--------------|
| T-001 | <title> | `<command that proves done>` | <dirs> |

Item loop rules (immutable):

- Implement ONLY inside the item's Allowed dirs + the config `scope` dirs.
- Acceptance command must PASS before commit. If an item has no checkable
  acceptance, it was wrongly admitted at the gate — park it, do not guess.
- One commit per item, message starts with its ref (`T-001: …`); work driven
  by a requirement also cites `REQ-<n>`.
- Never commit or push outside the `night-work/` branch.

## Scope Rules (immutable)

> Enforcement honesty: the write guard enforces the **union** of all items'
> allowed dirs (the allowlist). Per-item confinement to its own dirs is
> runner discipline (skill rule), not guard-enforced in v1.

1. Never write outside the allowed dirs — the write guard enforces the same rule.
2. Never install packages, merge, rebase, reset --hard, force-push, or push
   outside `night-work/*`.
3. A requirement that contradicts the repo: NEVER force it, NEVER silently
   skip it. Park a precisely worded question in ledger.md, mark the item
   BLOCKED here, move to the next item, mention it in the report.
4. A guard-blocked command: read `.night-work/blocked.log`, take the safe
   alternative, never retry the blocked command.

## Budget

- Nightly token cap: `<n>` · USD cap: `<n>`
- Per-item allowance: `<n>` tokens (= nightly tokens ÷ max(items, 2))
- Rule: an item past 1.5× its allowance and under 80% done → DEFER (log in
  ledger.md, move on). At/over 80% done → finish it first.
- Nightly cap reached → wrap up now, whatever is unfinished.

## Checkpoints (UTC)

- `<time>` — `<milestone>`
- `<time>` — `<milestone>`

Checkpoint rule: a missed checkpoint means the plan is too optimistic — trim
the tail (defer the lowest-priority item), log the trim here and in ledger.md.

## Log (append-only)

- `<UTC>` — `<event>`

## Wrap-Up Checklist (at deadline / WRAP UP NOW)

- [ ] Finish or park the current item (unfinished → commit `[WIP]`)
- [ ] Test audit: diff the tests dir vs the shift's base commit — deleted,
      weakened (assertions removed), or skipped tests
- [ ] Write `result.md` from `templates/report.md`, then render `result.html`
      via `scripts/report-html.py result.md` (see runner skill)
- [ ] Delete `.night-work/ACTIVE`
- [ ] Post the report summary in chat