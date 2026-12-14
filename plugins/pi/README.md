# night-work for pi

The extension in `extensions/night-work.ts` adapts your existing
`guard-bash.sh` / `guard-write.sh` / `heartbeat.sh` / `stop-hook.sh` to pi's
ExtensionAPI:

- `tool_call` → the same deterministic guards (bash commands, write/edit paths)
- `tool_result` → heartbeat
- `agent_before_settle` → the stop-loop: while a shift is active, asks for
  one more model request with the stop-hook's reason

## Install

```bash
# auto-discovered (user scope)
cp extensions/night-work.ts ~/.pi/agent/extensions/
# or project-local
cp extensions/night-work.ts .pi/extensions/
# or one-off
pi --extension ./extensions/night-work.ts
```

Then install the skills the same way you would any pi skill (copy/link
`plugins/night-work/skills/` — the `plan`, `run`, `wake`, `night-work-init`
skills), and set up the project once:

```
/night-work:night-work-init
```

## Locating the guard scripts

The extension finds `scripts/` by walking up from its own file (repo
checkout layout) or via `$NIGHT_WORK_PLUGIN_ROOT` pointing at the
`plugins/night-work/` directory. If neither resolves, tools are blocked
with the reason — fail closed, never silently unguarded.

## Field-verify on first run

The `sendMessage` reason-injection is defensive (signatures vary across
versions); the `continue: true` loop itself is the load-bearing piece.
If the reason text doesn't reach the model, the runner skill's turn-0
contract re-read still keeps the shift honest.
