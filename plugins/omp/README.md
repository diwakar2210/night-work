# night-work for omp (oh-my-pi)

Identical to the pi skin except the ExtensionAPI import
(`@oh-my-pi/pi-coding-agent`). Same events, same shared shell scripts:

- `tool_call` → guard-bash / guard-write (block with reason)
- `tool_result` → heartbeat
- `agent_before_settle` → stop-loop continuation while a shift is active

## Install

```bash
# auto-discovered (user scope)
cp extensions/night-work.ts ~/.omp/agent/extensions/
# or project-local
cp extensions/night-work.ts .omp/extensions/
# or one-off
omp --extension ./extensions/night-work.ts
```

Then link the skills (`plugins/night-work/skills/`) into omp's skill
discovery, and set up the project once:

```
/night-work:night-work-init
```

## Locating the guard scripts

`$NIGHT_WORK_PLUGIN_ROOT` (the `plugins/night-work/` directory) or
walk-up discovery from this file in a repo checkout. Unresolved scripts
=> tools blocked with an explanatory reason (fail closed).

## Field-verify on first run

Same caveats as the pi skin: the reason-injection via `sendMessage` is
best-effort across versions; the contract re-read at turn 0 carries the
shift regardless.
