/**
 * night-work plugin (opencode).
 *
 * File placement: drop this file into your project's `.opencode/plugins/`
 * (project-local) or `~/.config/opencode/plugins/` (global). OpenCode
 * loads it automatically at startup.
 *
 * Thin adapter over the shared shell scripts (same as the Claude/Codex
 * plugin and the pi/omp extensions):
 *   tool.execute.before -> guard-bash / guard-write (throw to block)
 *   tool.execute.after  -> heartbeat
 *   session.idle        -> stop-hook verdict (prompt the model to continue)
 *
 * Scripts are located via $NIGHT_WORK_PLUGIN_ROOT or by walking up from
 * this file (works in a repo checkout). Missing scripts => fail closed.
 */
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

interface PromptArgs {
  path: { id: string };
  body: { parts: Array<{ type: "text"; text: string }> };
}

interface OpencodeContext {
  client: {
    session: {
      prompt: (args: PromptArgs) => Promise<unknown>;
    };
  };
  directory: string;
  worktree: string;
}

function record(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null
    ? (value as Record<string, unknown>)
    : null;
}

function text(value: unknown): string | undefined {
  return typeof value === "string" ? value : undefined;
}

function findScriptsDir(): string | null {
  const candidates: string[] = [];
  const env = process.env.NIGHT_WORK_PLUGIN_ROOT;
  if (env) candidates.push(join(env, "scripts"), env);
  let dir = dirname(fileURLToPath(import.meta.url));
  for (let i = 0; i < 7; i++) {
    candidates.push(
      join(dir, "scripts"),
      join(dir, "night-work", "scripts"),
      join(dir, "plugins", "night-work", "scripts"),
    );
    dir = dirname(dir);
  }
  return candidates.find((c) => existsSync(join(c, "guard-bash.sh"))) ?? null;
}

/** Real bash, not the WSL shim: on Windows, PATH's first `bash` is
 * system32\bash.exe (WSL), which cannot run our scripts. Prefer Git Bash
 * by install path, then the first PATH hit outside system32. */
function findBash(): string {
  if (process.platform === "win32") {
    const pf = process.env.ProgramFiles ?? "C:\\Program Files";
    for (const c of [join(pf, "Git", "bin", "bash.exe"), join(pf, "Git", "usr", "bin", "bash.exe")]) {
      if (existsSync(c)) return c;
    }
    const where = spawnSync("where", ["bash"], { encoding: "utf8" });
    const good = (where.stdout ?? "")
      .split(/\r?\n/)
      .map((s) => s.trim())
      .filter(Boolean)
      .find((l) => !/system32/i.test(l));
    if (good) return good;
  }
  return "bash";
}

export const NightWork = async (ctx: OpencodeContext) => {
  const scriptsDir = findScriptsDir();
  const BASH = findBash();

  const run = (script: string, payload: string): { status: number; stdout: string; stderr: string } => {
    if (!scriptsDir) {
      return {
        status: 2,
        stdout: "",
        stderr:
          "night-work: guard scripts not found. Set NIGHT_WORK_PLUGIN_ROOT to the night-work plugin directory (the folder containing scripts/).",
      };
    }
    const r = spawnSync(BASH, [join(scriptsDir, script)], {
      input: payload,
      encoding: "utf8",
      timeout: 20_000,
      cwd: ctx.worktree || ctx.directory,
    });
    return {
      // Fail closed: spawn failure (null status) or ANY nonzero exit blocks.
      status: r.status ?? 2,
      stdout: (r.stdout ?? "").trim(),
      stderr: (r.stderr ?? "").trim(),
    };
  };

  const hookPayload = (toolInput: Record<string, unknown>) =>
    JSON.stringify({ tool_input: toolInput });

  const blockIfGuarded = (script: string, toolInput: Record<string, unknown>): void => {
    const r = run(script, hookPayload(toolInput));
    if (r.status !== 0) {
      throw new Error(r.stderr || "Blocked by the night-work guard");
    }
  };

  return {
    "tool.execute.before": async (input: unknown, output: unknown) => {
      const inRec = record(input);
      const outRec = record(output);
      const args = record(outRec?.args) ?? {};
      const tool = text(inRec?.tool) ?? "";

      if (tool === "bash") {
        const command = text(args.command);
        if (command !== undefined) blockIfGuarded("guard-bash.sh", { command });
      }
      if (tool === "write" || tool === "edit" || tool === "apply_patch") {
        const filePath = text(args.filePath) ?? text(args.path);
        if (filePath !== undefined) blockIfGuarded("guard-write.sh", { file_path: filePath });
      }
    },

    "tool.execute.after": async () => {
      run("heartbeat.sh", "{}");
    },

    event: async ({ event }: { event: unknown }) => {
      const ev = record(event);
      if (!ev || ev.type !== "session.idle") return;
      const props = record(ev.properties);
      const sessionID = text(props?.sessionID);
      if (!sessionID) return;

      const r = run("stop-hook.sh", "{}");
      if (r.status !== 0 || !r.stdout) return;
      let parsed: unknown;
      try {
        parsed = JSON.parse(r.stdout);
      } catch {
        return;
      }
      const payload = record(parsed);
      if (!payload || payload.decision !== "block") return; // shift over

      const reason = text(payload.reason) ?? "continue the night-work shift";
      try {
        await ctx.client.session.prompt({
          path: { id: sessionID },
          body: { parts: [{ type: "text", text: reason }] },
        });
      } catch {
        /* the runner skill re-reads the contract every turn anyway */
      }
    },
  };
};
