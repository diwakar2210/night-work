---
name: night-work-wake
description: End an active night-work shift early. /night-work:wake finishes the current item then wraps up; /night-work:wake now commits in-flight work as [WIP-STOPPED] and wraps up immediately.
---

# Night-Work Wake

Stops an active shift the clean way. Works in Claude Code as
`/night-work:wake` (and `:wake now`), in Codex as `$wake` (`wake now`),
and in any harness as "wake up, stop the shift".

## wake (finish the current item)

1. Run the current item to completion: acceptance must pass and the item
   must be committed (<T-id>: message) before anything else.
2. Then follow the runner skill's Wrap-up steps: test audit, result.md,
   delete `.night-work/ACTIVE`, post the summary.

## wake now (stop immediately)

1. Commit the in-flight state as `[WIP-STOPPED] <ref>: <summary>` — even if
   acceptance fails; the [WIP-STOPPED] marker means exactly "stopped
   mid-work, not claimed done".
2. Wrap up as above.

## Never

- Never delete `.night-work/ACTIVE` without writing result.md.
- Never leave uncommitted work behind: [WIP-STOPPED] commits are the
  exception that proves the rule; a stopped shift ends recorded.