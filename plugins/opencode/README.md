# night-work for opencode

`.opencode/plugins/night-work.ts` is a standard opencode plugin (V1
shape): it adapts the shared shell scripts to opencode's hook points.

- `tool.execute.before` → guard-bash / guard-write (throws to block)
- `tool.execute.after` → heartbeat
- `session.idle` → stop-hook verdict; on "keep working" it prompts the
  session with the reason (the stop-loop)

## Install

Project-local (auto-loaded at startup):

```bash
cp -R .opencode /your/project/        # or merge plugins/ into an existing .opencode/
```

…or global: copy `night-work.ts` into `~/.config/opencode/plugins/`.

Then link the skills (`plugins/night-work/skills/`) into opencode's
skill discovery and set up the project once:

```
/night-work:night-work-init
```

## Locating the guard scripts

`$NIGHT_WORK_PLUGIN_ROOT` (= the `plugins/night-work/` directory of a
night-work checkout) or walk-up discovery in a repo checkout. Unresolved
=> tools blocked with an explanatory error (fail closed).

## Field-verify on first run

This skin targets opencode's classic V1 plugin API
(`export const Plugin = async (ctx) => ({...})`). If your opencode build
uses the newer V2 promise API, adapt the export shape — the guard logic
and verdict mapping stay identical.
