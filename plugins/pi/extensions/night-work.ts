/**
 * night-work extension (pi / omp family).
 *
 * Thin adapter: all policy lives in the shared shell scripts
 * (guard-bash.sh, guard-write.sh, heartbeat.sh, stop-hook.sh) — this
 * extension only translates harness events into the hook-JSON those
 * scripts already understand, and maps verdicts back.
 *
 *   tool_call            -> guard-bash / guard-write (block the tool)
 *   tool_result          -> heartbeat
 *   agent_before_settle  -> stop-hook verdict (continue the shift?)
 *
 * Scripts are located via $NIGHT_WORK_PLUGIN_ROOT or by walking up from
 * this file (works in a repo checkout). Missing scripts => fail closed.
 */
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

/** Narrow unknown to a record (every handler payload is untrusted-shaped). */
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
  for (let i = 0; i < 6; i++) {
    candidates.push(
      join(dir, "scripts"),
      join(dir, "night-work", "scripts"),
      join(dir, "plugins", "night-work", "scripts"),
    );
    dir = dirname(dir);
  }
  return candidates.find((c) => existsSync(join(c, "guard-bash.sh"))) ?? null;
}

/** Message injection whose signature varies across pi/omp versions —
 * feature-detected at runtime; every call is best-effort. */
interface MessageSender {
  sendMessage?: (text: string, kind?: string) => unknown;
  sendUserMessage?: (text: string) => unknown;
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

export default function (pi: ExtensionAPI) {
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
      cwd: process.cwd(),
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

  pi.on("tool_call", async (event) => {
    const ev = record(event);
    const input = record(ev?.input) ?? {};
    const name = text(ev?.toolName) ?? "";

    if (name === "bash") {
      const command = text(input.command);
      if (command !== undefined) {
        const r = run("guard-bash.sh", hookPayload({ command }));
        if (r.status !== 0) {
          return { block: true, reason: r.stderr || "Blocked by the night-work guard" };
        }
      }
    }

    if (name === "write" || name === "edit") {
      const filePath = text(input.path) ?? text(input.filePath);
      if (filePath !== undefined) {
        const r = run("guard-write.sh", hookPayload({ file_path: filePath }));
        if (r.status !== 0) {
          return { block: true, reason: r.stderr || "Blocked by the night-work guard" };
        }
      }
    }

    return undefined;
  });

  pi.on("tool_result", async () => {
    run("heartbeat.sh", "{}");
  });

  // The stop-loop equivalent: while a shift is active and the deadline has
  // not passed (or wrap-up was just requested), keep the model going.
  pi.on("agent_before_settle", async () => {
    const r = run("stop-hook.sh", "{}");
    if (r.status !== 0 || !r.stdout) return undefined; // no verdict -> do not force
    let parsed: unknown;
    try {
      parsed = JSON.parse(r.stdout);
    } catch {
      return undefined;
    }
    const payload = record(parsed);
    if (!payload || payload.decision !== "block") return undefined; // shift over

    const reason = text(payload.reason) ?? "continue the night-work shift";
    // Best-effort reason injection: `continue: true` alone still re-invokes
    // the model, and the runner skill re-reads the contract every turn.
    const sender = pi as unknown as MessageSender;
    try {
      if (typeof sender.sendMessage === "function") sender.sendMessage(reason, "custom");
      else if (typeof sender.sendUserMessage === "function") sender.sendUserMessage(reason);
    } catch {
      /* signatures vary; the continuation itself is what matters */
    }
    return { continue: true };
  });
}
