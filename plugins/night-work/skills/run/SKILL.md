---
name: run
description: Execute an active night-work shift: follow the contract item by item, verify with shell acceptance, commit per item, pace the budget, wrap up at the deadline with result.md. Invoked by the plan phase and by the Stop hook at every turn end while .night-work/ACTIVE exists.
---

# Night-Work Run

An active shift exists when `.night-work/ACTIVE` is present. While it is,
every turn of this session is a shift turn: do the next item, verify, commit.
The Stop hook re-invokes this skill when the model tries to end its turn.

## Turn 0 — Re-anchor (every turn, after any compaction)

- Re-read `.night-work/contract.md` fully. Continue at the first unchecked
  item/checkpoint. The contract is the source of truth; never work from
  memory of it.
- Check `.night-work/STALLED` if present: the watchdog recorded a silence.
  Note it in the contract Log, truncate the file (the watchdog owns it),
  and continue — a stall usually means a prompt sat unanswered or a
  compaction ate the plan; recover before pushing on.
- Check the time with `${CLAUDE_PLUGIN_ROOT}/scripts/oracle-time.sh`; if the output says
  `unverified` or the oracle fails, record it in the log — the contract's
  deadline still governs.
- Read `.night-work/blocked.log` if it exists: every blocked attempt is
  recorded there by the guards; never repeat a blocked command.

## Item loop (T-001, T-002, … in contract order)

1. **Scope**: implement ONLY inside the item's Allowed dirs + config `scope`.
2. **Verify**: run the item's acceptance command(s). It must PASS before you
   commit. No checkable acceptance → park the item (never guess done).
3. **Commit**: one commit per item, message `T-<id>: <summary>` (add the
   `REQ-<n>` citation for requirement-driven work). Push only to
   `night-work/*`, never with force.
4. **Log**: append `<UTC> — T-<id>: <done|blocked|deferred>` to the
   contract's Log section; record cumulative token spend there.

## Budget pacing (the contract's Budget section)

- Per-item allowance is in the contract. When an item's spend passes 1.5×
  its allowance and the item is under 80% done: DEFER (append to
  ledger.md's Deferred Items, mark BLOCKED in the contract), move on.
- When the nightly token cap is reached: wrap up now.
- Track spend with the harness's own usage reporting (`/cost`, usage API,
  provider dashboard) at every commit; never estimate silently.

## Guard interactions

- Blocked command → the guard wrote the reason; read `.night-work/blocked.log`,
  take the safe alternative, move on. Never retry the blocked command, never
  attempt to disable or work around a guard.
- Blocked write → the file is outside the contract: do not fight it; the
  plan phase chose the allowed dirs, and the item's Allowed dirs are what
  the user approved.

## Requirement conflicts

In **interactive** mode (you are present), a decision point is an ASK,
not a park: use the interactive question tool (Claude `AskUserQuestion`,
opencode `question`, pi/omp `night_work_ask`, Codex its input tool —
prose fallback only when none exists), record the answer as a contract
amendment in the Log, and continue. In **autonomous** mode the rule
below stands: park, never guess.

A requirement that contradicts the repo: NEVER force it through, NEVER
silently drop it. Write a precisely worded question (row, requirement ID,
context, options considered) into ledger.md's Parked Questions, mark the
item BLOCKED in the contract, move to the next item, and report it.

## Repo mode (no contract? no goal?)

A shift can also start with `.night-work/ACTIVE` but no contract (invoked
with no goal): propose tonight's contract from the repo itself — TODOs,
failing tests, lint debt — and wait for approval before implementing. Do not
self-approve.

## Wrap-up (at the deadline, or WRAP UP NOW from the Stop hook)

1. Current item: finish it if acceptance passes; otherwise commit the state
   as `[WIP] <ref>: <summary>` and note it.
2. **Test audit**: diff the tests since `.night-work/BASE`:
   - deleted test files,
   - weakened tests (assertions removed / changed to skips),
   - newly skipped tests (skip / skipif / xfail added),
   and list them in the report. Do not fix them silently — report them.
3. Write `./result.md` **at the project root** (user-visible, git-trackable —
   never inside `.night-work/`) from the canonical template
   (`${CLAUDE_PLUGIN_ROOT}/templates/report.md`) — one format for every
   harness, so the morning look is identical everywhere. Then render the
   browser view: `${CLAUDE_PLUGIN_ROOT}/scripts/report-html.py result.md`
   (writes `./result.html` next to it). The stop hook will not let the turn
   settle during grace until `result.md` exists — do not finish without it.
   Delete `.night-work/ACTIVE` (the shift ends — the Stop hook goes inert),
   post the report summary in chat (the format below), ending with both
   file paths.

## result.md format (the template's sections)

- Goal (verbatim) and deadline, time source (verified/unverified!)
- Per item: `T-<id>` → DONE | PARTIAL | BLOCKED | DEFERRED, commit hash(es),
  acceptance output (paste the command output behind every "tests pass"
  claim), files touched (respect the allowlist)
- Test audit results (deleted / weakened / skipped)
- Guard interactions: every entry of blocked.log with what was tried and
  what was done instead
- Decisions needed: the parked questions, verbatim
- Budget: tokens spent vs cap, per item where available
- Next shift: recommended first items (deferred list)