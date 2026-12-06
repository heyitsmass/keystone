// keystone ledger gate for OpenCode 2.x (the V2 plugin API).
//
// Template: opencode/install.py fills in the two paths below and writes this
// file to <opencode config>/plugins/keystone-ledger-gate.js. Edit the template,
// not the installed copy; reinstalling overwrites it. opencode/v1/ has the
// OpenCode 1.x version.
//
// Claude Code runs ledger_gate.py as a Stop hook. OpenCode 2.x's closest hook is
// the session's experimental.idle hook, which runs when a session finishes its
// model work and is about to go idle; input admitted from it runs in the same
// execution, so the session keeps going (under `opencode run` too). This plugin
// runs the same script there with a Stop-shaped event, and when it answers
// "block" sends the reason back into the session as the next prompt. The script
// owns the ledger parsing, the opt-out (.keystone/config.json
// {"ledger_gate": false}), the leftover-ledger rule (a ledger last written
// before the session was created doesn't count; the session's created time goes
// along as keystone_session_start), plan mode, waiting on background subagents
// (the idle hook lists them) and the loop guard (it gives up after 3 pushes with
// the ledger unchanged). OpenCode doesn't run the idle hook after an interrupted
// or failed turn (Claude Code skips its Stop hook for those too). Skipped for
// subagent sessions. A server plugin has no toast, so the give-up notice isn't
// shown; the gate just stops pushing. Silent on every error. No dependencies:
// OpenCode accepts a default export of { id, setup } without @opencode/plugin.
import { spawn } from "node:child_process";

const PYTHON = "__KEYSTONE_PYTHON__";
const GATE = "__KEYSTONE_LEDGER_GATE__";
const TIMEOUT_MS = 10000;
const REASON_PREFIX = "Keystone ledger gate:";

// Run ledger_gate.py in hook mode on one event; resolve to its JSON output or null.
function runGate(cwd, event) {
  return new Promise((resolve) => {
    let child;
    try {
      child = spawn(PYTHON, [GATE], { cwd, stdio: ["pipe", "pipe", "ignore"], windowsHide: true });
    } catch {
      child = undefined;
    }
    if (!child?.stdout || !child.stdin) {
      resolve(null);
      return;
    }
    let out = "";
    const timer = setTimeout(() => {
      try { child.kill(); } catch {} // keystone: ignore (already exited)
      resolve(null);
    }, TIMEOUT_MS);
    child.on("error", () => {
      clearTimeout(timer);
      resolve(null);
    });
    child.stdout.setEncoding("utf8");
    child.stdout.on("data", (chunk) => { out += chunk; });
    child.on("close", (code) => {
      clearTimeout(timer);
      if (code !== 0 || !out.trim()) return resolve(null);
      try {
        resolve(JSON.parse(out));
      } catch {
        resolve(null);
      }
    });
    child.stdin.on("error", () => {});
    child.stdin.end(JSON.stringify(event));
  });
}

export default {
  id: "keystone-ledger-gate",
  async setup(ctx) {
    const base = ctx?.location?.directory || process.cwd();
    const running = new Set();
    const agents = new Map(); // sessionID -> agent of the latest model request
    const pushed = new Set(); // sessions whose latest prompt is the gate's own push

    async function gate(sessionID, background) {
      const session = await ctx.session.get({ sessionID });
      if (!session || typeof session !== "object" || session.parentID) return; // subagent sessions report to their parent
      const agent = agents.get(sessionID) ?? session.agent;
      const created = session.time?.created;
      const out = await runGate(base, {
        session_id: sessionID,
        cwd: base,
        hook_event_name: "Stop",
        stop_hook_active: pushed.has(sessionID), // idle again after our own push
        permission_mode: agent === "plan" ? "plan" : "default",
        // ms -> s. Missing: the script falls back to when it first saw this session.
        keystone_session_start: typeof created === "number" ? created / 1000 : undefined,
        // Work still running ("subagent", "shell", ...); the script waits while a subagent is among it.
        background_tasks: (Array.isArray(background) ? background : []).map((b) => ({ type: String(b?.kind ?? "") })),
      });
      if (out?.decision === "block" && typeof out.reason === "string") {
        await ctx.session.prompt({ sessionID, text: out.reason });
      }
    }

    // Tells the gate's own pushes from the user's prompts.
    await ctx.session.hook("prompt", (event) => {
      try {
        const id = event?.sessionID;
        if (typeof id !== "string") return;
        if (String(event.prompt?.text ?? "").startsWith(REASON_PREFIX)) pushed.add(id);
        else pushed.delete(id);
      } catch {
        // Never let the gate break a prompt.
      }
    });

    await ctx.session.hook("context", (event) => {
      try {
        if (typeof event?.sessionID === "string" && typeof event.agent === "string") agents.set(event.sessionID, event.agent);
      } catch {
        // Never let the gate break a model request.
      }
    });

    await ctx.session.hook("experimental.idle", async (event) => {
      const id = event?.sessionID;
      if (typeof id !== "string" || running.has(id)) return;
      running.add(id);
      try {
        await gate(id, event.background);
      } catch {
        // Never let the gate break a session.
      } finally {
        running.delete(id);
      }
    });
  },
};
