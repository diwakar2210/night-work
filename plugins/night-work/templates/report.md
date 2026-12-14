# Night Shift Report — <date>

**Goal:** <verbatim user goal>
**Window:** <shift start ISO> → <deadline ISO> (schedule complement) · mode: <autonomous|interactive>
**Time source:** <verified (<source>, offset <n>s) | unverified (system clock)>

## Outcome

<one sentence: achieved / partial / blocked — and the single most important caveat>

## Items

| Ref | Title | Status | Commit | Evidence |
|-----|-------|--------|--------|----------|
| T-001 | <title> | DONE | `<hash>` | <acceptance command output, trimmed> |

Status vocabulary: `DONE` · `PARTIAL` (committed `[WIP]`, acceptance failed)
· `BLOCKED` (parked question) · `DEFERRED` (budget/scope cut)

## Test audit

Tests since the shift's base commit (`<BASE hash>`):

- Deleted test files: <list or none>
- Weakened (assertions removed / replaced by skips): <list or none>
- Newly skipped (`skip` / `skipif` / `xfail` added): <list or none>

## Guard interactions

< every `.night-work/blocked.log` entry, with what was tried and what was
done instead — verbatim, trimmed; or "none" >

## Decisions needed

<parked questions verbatim, numbered; or "none" — the shift needed nothing>

## Budget

- Tokens: <spent> / <cap> · USD: <spent> / <cap>
- Per item: <T-001: used/allowance, T-002: …>

## Deferred / next shift

- <first items for the next run, with their parked questions if any>

## Files

- This report: `result.md` (+ rendered `result.html`)
- Ledger: `.night-work/ledger.md` (persisted questions + deferrals)
- Contract: `.night-work/contract.md`
