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

/** Interactive question tool for the model. pi/omp expose no model-facing
 * question tool of their own, so the extension registers one backed by
 * ctx.ui (select/input — feature-detected, signatures vary by version).
 * In headless/no-UI contexts it degrades to an explicit "no answer"
 * string and the skills fall back to asking in prose. */
type SelectFn = (message: string, options: string[]) => Promise<unknown>;
type InputFn = (message: string, placeholder?: string) => Promise<unknown>;

function asSelect(value: unknown): SelectFn | null {
  return typeof value === "function" ? (value as SelectFn) : null;
}

function asInput(value: unknown): InputFn | null {
  return typeof value === "function" ? (value as InputFn) : null;
}

const ASK_SCHEMA = {
  type: "object",
  properties: {
    questions: {
      type: "array",
      minItems: 1,
      items: {
        type: "object",
        properties: {
          question: { type: "string", description: "The question to ask the user" },
          options: {
            type: "array",
            items: { type: "string" },
            description: "Choices to offer; omit for a free-text answer",
          },
          allow_custom: {
            type: "boolean",
            description: "Allow a free-text answer alongside the options (default true)",
          },
        },
        required: ["question"],
      },
    },
  },
  required: ["questions"],
};

async function askQuestions(ctx: unknown, params: unknown): Promise<string> {
  const ui = record(record(ctx)?.ui);
  const list = record(params)?.questions;
  const questions = Array.isArray(list) ? list : [];
  const out: string[] = [];
  for (let i = 0; i < questions.length; i++) {
    const q = record(questions[i]);
    const question = text(q?.question) ?? "(no question text)";
    const raw = q?.options;
    const options = Array.isArray(raw) ? raw.map((o) => text(o) ?? String(o)).filter(Boolean) : [];
    const allowCustom = q?.allow_custom !== false;

    let answer: string | undefined;
    const select = ui ? asSelect(ui.select) : null;
    const input = ui ? asInput(ui.input) : null;
    try {
      if (select && options.length > 0 && !allowCustom) {
        answer = text(await select(question, options));
      } else if (select && options.length > 0) {
        // options plus a free-text escape hatch, when the UI supports both
        const picked = text(await select(question, [...options, "✏️ Other (type an answer)"]));
        if (picked && picked.startsWith("✏️") && input) {
          answer = text(await input(question, "Your answer")) ?? picked;
        } else {
          answer = picked;
        }
      } else if (input) {
        answer = text(await input(question, ""));
      }
    } catch {
      answer = undefined; // headless / UI unavailable -> prose fallback upstream
    }
    out.push(`${i + 1}. ${question}\n   -> ${answer ?? "(no answer — interactive UI unavailable; ask in plain chat)"}`);
  }
  return out.join("\n");
}

function registerAskTool(pi: ExtensionAPI): void {
  const host = pi as unknown as { registerTool?: unknown };
  if (typeof host.registerTool !== "function") return;
  const registerTool = host.registerTool as (tool: unknown) => void;
  try {
    registerTool({
      name: "night_work_ask",
      label: "Ask the user",
      description:
        "Ask the user one or more interactive questions (multiple choice when options are given, free text otherwise) and return their answers. Use during night-work planning/init whenever a decision is needed; batch every open question into one call.",
      parameters: ASK_SCHEMA,
      async execute(_toolCallId: string, params: unknown, _signal: unknown, _onUpdate: unknown, ctx: unknown) {
        const answers = await askQuestions(ctx, params);
        return { content: [{ type: "text", text: answers }], details: { answers } };
      },
    });
  } catch {
    /* registration unsupported in this build — skills fall back to prose */
  }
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
  registerAskTool(pi);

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
