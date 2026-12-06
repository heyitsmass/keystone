// keystone session guards for OpenCode 2.x (the V2 plugin API).
//
// Template: opencode/install.py fills in the two paths below and writes this
// file to <opencode config>/plugins/keystone-guards.js. Edit the template,
// not the installed copy; reinstalling overwrites it. opencode/v1/ has the
// OpenCode 1.x version.
//
// Runs keystone_hook.py --guards-only, the script behind the Claude Code
// SessionStart / PostToolUse / PostToolUseFailure hooks, with Claude-shaped
// events, and appends what it returns to the tool result the model reads:
// - loop guard: every shell call goes to the script with its command and output
//   (as a failure when it exited non-zero), and every edit with its file, so the
//   same failure 3 times, or after 3 rounds of patching the same file, gets one
//   note to stop retrying and find the root cause;
// - context reminder: the tokens of the session's latest model step
//   (session.step.ended) and the model's context limit (the model list, for the
//   model the `context` hook reports) go along, so the script can say once, at
//   70% by default, not to rush because of it;
// - ledger reminder: when OpenCode compacts a session (the `compaction` hook),
//   the script's open ledger rows are added to the compaction request's system
//   prompt so the summary keeps them, and the reminder itself goes on the
//   session's next tool result. A session's first tool result gets the startup
//   variant (a ledger updated in the last 24 hours). OpenCode has no resume
//   event, so there is no resume reminder.
// A note for a call made from Code Mode (inside the `execute` tool), or for a
// call that failed outright, goes on the next tool result the model reads.
// The script owns the rules, the .keystone/config.json opt-outs and the state.
// Subagent sessions get no ledger reminders. Silent on every error. No
// dependencies: OpenCode accepts a default export of { id, setup } without
// @opencode/plugin.
import { spawn } from "node:child_process";
import path from "node:path";

const PYTHON = "__KEYSTONE_PYTHON__";
const HOOK = "__KEYSTONE_HOOK__";
const TIMEOUT_MS = 10000;
const SHELL_TOOLS = new Set(["shell", "bash"]);
const EDIT_TOOLS = new Set(["write", "edit", "multiedit", "patch", "apply_patch"]);
const COMPACTION_NOTE =
  "Keystone: keep the completion ledger below in the summary (request line and every open row); the work continues after compaction.";

// Run keystone_hook.py on one event; resolve to the note it adds, or "".
function runHook(cwd, event) {
  return new Promise((resolve) => {
    let child;
    try {
      child = spawn(PYTHON, [HOOK, "--guards-only"], { cwd, stdio: ["pipe", "pipe", "ignore"], windowsHide: true });
    } catch {
      child = undefined;
    }
    if (!child?.stdout || !child.stdin) {
      resolve("");
      return;
    }
    let out = "";
    const timer = setTimeout(() => {
      try { child.kill(); } catch {} // keystone: ignore (already exited)
      resolve("");
    }, TIMEOUT_MS);
    child.on("error", () => {
      clearTimeout(timer);
      resolve("");
    });
    child.stdout.setEncoding("utf8");
    child.stdout.on("data", (chunk) => { out += chunk; });
    child.on("close", (code) => {
      clearTimeout(timer);
      if (code !== 0 || !out.trim()) return resolve("");
      try {
        resolve(JSON.parse(out)?.hookSpecificOutput?.additionalContext || "");
      } catch {
        resolve("");
      }
    });
    child.stdin.on("error", () => {});
    child.stdin.end(JSON.stringify(event));
  });
}

// The file an edit tool touched (the first one, for patch), as an absolute path.
function editedFile(input, metadata, base) {
  let p = [input?.path, input?.filePath, input?.file_path].find((x) => typeof x === "string" && x);
  if (!p && Array.isArray(metadata?.files)) {
    const f = metadata.files.find((x) => x?.status !== "deleted" && x?.type !== "delete");
    p = f?.movePath ?? f?.file ?? f?.filePath;
  }
  if (typeof p !== "string" || !p) return undefined;
  return path.isAbsolute(p) ? p : path.resolve(base, p);
}

// What a completed shell call printed: the captured output, else the result's text parts.
function shellText(result) {
  if (typeof result?.output?.output === "string") return result.output.output;
  if (typeof result?.content === "string") return result.content;
  if (Array.isArray(result?.content)) {
    return result.content.filter((p) => p?.type === "text" && typeof p.text === "string" && !/^Exit code: /.test(p.text)).map((p) => p.text).join("\n");
  }
  return typeof result?.output === "string" ? result.output : "";
}

// The tool result with `text` added where the model reads it, or undefined when it has no text to extend.
function withNote(result, text) {
  const content = result?.content;
  if (typeof content === "string") return { ...result, content: `${content}\n\n${text}` };
  if (Array.isArray(content)) return { ...result, content: [...content, { type: "text", text }] };
  if (content === undefined && typeof result?.output === "string") {
    return { ...result, content: [{ type: "text", text: result.output }, { type: "text", text }] };
  }
  return undefined;
}

export default {
  id: "keystone-guards",
  async setup(ctx) {
    const base = ctx?.location?.directory || process.cwd();
    const usage = new Map(); // sessionID -> tokens in use after the latest model step
    const models = new Map(); // sessionID -> { id, providerID } of the latest model request
    const limits = new Map(); // "providerID/modelID" -> promise of the model's context window
    const checked = new Map(); // sessionID -> the usage last sent to the script
    const pending = new Map(); // sessionID -> notes for the next tool result the model reads
    const started = new Set(); // sessions whose first tool call was seen

    // The session when it is a top-level one; subagent sessions report to their parent.
    const topLevel = async (id) => {
      try {
        const session = await ctx.session.get({ sessionID: id });
        return session && typeof session === "object" && !session.parentID ? session : undefined;
      } catch {
        return undefined;
      }
    };
    const sessionStart = (id, source) => runHook(base, { session_id: id, cwd: base, hook_event_name: "SessionStart", source });
    const hold = (id, note) => {
      if (note) pending.set(id, [...(pending.get(id) ?? []), note]);
    };
    const limitOf = (model) => {
      if (!model?.id) return Promise.resolve(undefined);
      const key = `${model.providerID}/${model.id}`;
      if (!limits.has(key)) {
        limits.set(key, (async () => {
          try {
            const listed = await ctx.model.list();
            const all = Array.isArray(listed) ? listed : listed?.data;
            const info = (all ?? []).find((m) => m?.providerID === model.providerID && (m.id === model.id || m.modelID === model.id));
            const limit = info?.limit?.context;
            return typeof limit === "number" && limit > 0 ? limit : undefined;
          } catch {
            limits.delete(key); // try again on the next call
            return undefined;
          }
        })());
      }
      return limits.get(key);
    };

    // Token usage: one event per finished model step. Runs until cleanup.
    const stop = new AbortController();
    (async () => {
      const events = ctx.event.subscribe({ types: ["session.step.ended", "session.compaction.ended"], signal: stop.signal });
      for await (const event of events) {
        try {
          const id = event?.data?.sessionID;
          if (typeof id !== "string") continue;
          if (event.type === "session.compaction.ended") {
            usage.delete(id); // the tokens from before the compaction no longer apply
            continue;
          }
          const t = event.data.tokens;
          const used = (t?.input ?? 0) + (t?.cache?.read ?? 0) + (t?.cache?.write ?? 0);
          if (used > 0) usage.set(id, used);
        } catch {
          // Never let the guards break a session.
        }
      }
    })().catch(() => {});

    await ctx.session.hook("context", (event) => {
      try {
        if (typeof event?.sessionID === "string" && event.model?.id) models.set(event.sessionID, event.model);
      } catch {
        // Never let the guards break a model request.
      }
    });

    await ctx.session.hook("compaction", async (event) => {
      try {
        const id = event?.sessionID;
        if (typeof id !== "string") return;
        usage.delete(id);
        checked.delete(id);
        started.add(id);
        if (!(await topLevel(id))) return;
        // Also re-arms the context reminder for the compacted session.
        const note = await sessionStart(id, "compact");
        if (!note) return;
        if (Array.isArray(event.system)) event.system.push({ type: "text", text: `${COMPACTION_NOTE}\n\n${note}` });
        hold(id, note);
      } catch {
        // Never let the guards break a compaction.
      }
    });

    await ctx.tool.hook("execute.after", async (event) => {
      try {
        const id = event?.sessionID;
        if (typeof id !== "string") return;
        const notes = [];
        if (!started.has(id)) {
          started.add(id);
          if (await topLevel(id)) hold(id, await sessionStart(id, "startup"));
        }

        const tool = event.tool;
        const input = event.input && typeof event.input === "object" ? event.input : {};
        const result = event.status === "completed" ? event.result : undefined;
        const hookEvent = { session_id: id, cwd: base, hook_event_name: "PostToolUse", tool_name: tool, tool_input: {} };
        if (SHELL_TOOLS.has(tool)) {
          hookEvent.tool_name = "Bash";
          hookEvent.tool_input = { command: input.command };
          const exit = result?.metadata?.exit ?? result?.output?.exitCode;
          if (!result) {
            Object.assign(hookEvent, { hook_event_name: "PostToolUseFailure", error: String(event.error?.message ?? "failed") });
          } else if (typeof exit === "number" && exit !== 0) {
            Object.assign(hookEvent, { hook_event_name: "PostToolUseFailure", error: `Exit code ${exit}\n${shellText(result)}` });
          } else {
            hookEvent.tool_response = { stdout: shellText(result), stderr: "", interrupted: false };
          }
        } else if (EDIT_TOOLS.has(tool)) {
          if (!result) return; // a failed edit changed nothing
          hookEvent.tool_name = "Edit";
          hookEvent.tool_input = { file_path: editedFile(input, result.metadata, base) };
        }
        const used = usage.get(id);
        if (used) {
          const model = models.get(id);
          hookEvent.keystone_context = { used, limit: await limitOf(model), model: model?.id ?? "" };
        }
        // Other tools only matter to the context reminder, and only when the usage moved.
        if (SHELL_TOOLS.has(tool) || EDIT_TOOLS.has(tool) || (used && checked.get(id) !== used)) {
          if (used) checked.set(id, used);
          const note = await runHook(base, hookEvent);
          if (note) notes.push(note);
        }

        if (event.codemode || !result) {
          // Code Mode's JavaScript, or nobody, reads this result: hold the notes for the next one the model reads.
          for (const note of notes) hold(id, note);
          return;
        }
        const all = [...(pending.get(id) ?? []), ...notes];
        if (!all.length) return;
        const next = withNote(result, all.join("\n\n"));
        if (!next) return;
        pending.delete(id);
        event.result = next;
      } catch {
        // Never let the guards break a tool call.
      }
    });

    return () => stop.abort();
  },
};
