// keystone session guards for OpenCode.
//
// Template: opencode/install.py fills in the two paths below and writes this
// file to <opencode config>/plugins/keystone-guards.js. Edit the template,
// not the installed copy; reinstalling overwrites it.
//
// Runs keystone_hook.py --guards-only, the script behind the Claude Code
// SessionStart / PostToolUse / PostToolUseFailure hooks, with Claude-shaped
// events, and appends what it returns to the tool output the model reads:
// - loop guard: every bash call goes to the script with its command and output
//   (as a failure when it exited non-zero), and every edit with its file, so the
//   same failure 3 times, or after 3 rounds of patching the same file, gets one
//   note to stop retrying and find the root cause;
// - context reminder: the session's latest assistant token usage (message.updated)
//   and the model's context limit (experimental.chat.system.transform) go along,
//   so the script can say once, at 70% by default, not to rush because of it;
// - ledger reminder: when OpenCode compacts a session
//   (experimental.session.compacting), the script's open ledger rows are added
//   to the compaction prompt so the summary keeps them, and the reminder itself
//   goes on the session's next tool result. A session's first tool result gets
//   the startup variant (a ledger updated in the last 24 hours). OpenCode has no
//   resume event, so there is no resume reminder.
// The script owns the rules, the .keystone/config.json opt-outs and the state.
// Subagent sessions get no ledger reminders. Silent on every error.
import { spawn } from "node:child_process";
import path from "node:path";

const PYTHON = "__KEYSTONE_PYTHON__";
const HOOK = "__KEYSTONE_HOOK__";
const TIMEOUT_MS = 10000;
const SHELL_TOOLS = new Set(["bash"]);
const EDIT_TOOLS = new Set(["write", "edit", "multiedit", "apply_patch", "patch"]);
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

// The file an edit tool touched (the first one, for apply_patch), as an absolute path.
function editedFile(args, metadata, base) {
  let p = typeof args?.filePath === "string" ? args.filePath : undefined;
  if (!p && Array.isArray(metadata?.files)) {
    const f = metadata.files.find((x) => x?.type !== "delete");
    p = f?.movePath ?? f?.filePath;
  }
  if (typeof p !== "string" || !p) return undefined;
  return path.isAbsolute(p) ? p : path.resolve(base, p);
}

export const KeystoneGuards = async ({ client, directory, worktree } = {}) => {
  const base = directory || worktree || process.cwd();
  const usage = new Map(); // sessionID -> { used, model } from the latest assistant message
  const limits = new Map(); // sessionID -> the model's context window
  const checked = new Map(); // sessionID -> the usage last sent to the script
  const pending = new Map(); // sessionID -> ledger reminder for the next tool result
  const started = new Set(); // sessions whose first tool call was seen

  // The session when it is a top-level one; subagent sessions report to their parent.
  const topLevel = async (id) => {
    const session = (await client.session.get({ path: { id } }))?.data;
    return session && !session.parentID ? session : undefined;
  };
  const sessionStart = (id, cwd, source) => runHook(cwd, { session_id: id, cwd, hook_event_name: "SessionStart", source });

  return {
    event: async ({ event }) => {
      try {
        const info = event?.properties?.info;
        if (event?.type !== "message.updated" || info?.role !== "assistant" || typeof info.sessionID !== "string") return;
        const t = info.tokens;
        const used = (t?.input ?? 0) + (t?.cache?.read ?? 0) + (t?.cache?.write ?? 0);
        if (used > 0) usage.set(info.sessionID, { used, model: info.modelID ?? "" });
      } catch {
        // Never let the guards break a session.
      }
    },
    "experimental.chat.system.transform": async (input) => {
      const limit = input?.model?.limit?.context;
      if (typeof input?.sessionID === "string" && typeof limit === "number" && limit > 0) limits.set(input.sessionID, limit);
    },
    "experimental.session.compacting": async (input, output) => {
      try {
        const id = input?.sessionID;
        if (typeof id !== "string") return;
        usage.delete(id); // the tokens from before the compaction no longer apply
        checked.delete(id);
        started.add(id);
        const session = await topLevel(id);
        if (!session) return;
        // Also re-arms the context reminder for the compacted session.
        const note = await sessionStart(id, session.directory || base, "compact");
        if (!note) return;
        if (Array.isArray(output?.context)) output.context.push(`${COMPACTION_NOTE}\n\n${note}`);
        pending.set(id, note);
      } catch {
        // Never let the guards break a compaction.
      }
    },
    "tool.execute.after": async (input, output) => {
      try {
        const id = input?.sessionID;
        if (typeof id !== "string" || typeof output?.output !== "string") return;
        const notes = [];
        if (!started.has(id)) {
          started.add(id);
          const session = await topLevel(id);
          if (session) pending.set(id, await sessionStart(id, session.directory || base, "startup"));
        }
        if (pending.get(id)) notes.push(pending.get(id));
        pending.delete(id);

        const tool = input.tool;
        const event = { session_id: id, cwd: base, hook_event_name: "PostToolUse", tool_name: tool, tool_input: {} };
        if (SHELL_TOOLS.has(tool)) {
          const exit = output.metadata?.exit;
          event.tool_name = "Bash";
          event.tool_input = { command: input.args?.command };
          if (typeof exit === "number" && exit !== 0) {
            Object.assign(event, { hook_event_name: "PostToolUseFailure", error: `Exit code ${exit}\n${output.output}` });
          } else {
            event.tool_response = { stdout: output.output, stderr: "", interrupted: false };
          }
        } else if (EDIT_TOOLS.has(tool)) {
          event.tool_name = "Edit";
          event.tool_input = { file_path: editedFile(input.args, output.metadata, base) };
        }
        const u = usage.get(id);
        if (u) event.keystone_context = { used: u.used, limit: limits.get(id), model: u.model };
        // Other tools only matter to the context reminder, and only when the usage moved.
        if (SHELL_TOOLS.has(tool) || EDIT_TOOLS.has(tool) || (u && checked.get(id) !== u.used)) {
          if (u) checked.set(id, u.used);
          const note = await runHook(base, event);
          if (note) notes.push(note);
        }
        if (notes.length) output.output += "\n\n" + notes.join("\n\n");
      } catch {
        // Never let the guards break a tool call.
      }
    },
  };
};
