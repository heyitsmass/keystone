// keystone ledger gate for OpenCode.
//
// Template: opencode/install.py fills in the two paths below and writes this
// file to <opencode config>/plugins/keystone-ledger-gate.js. Edit the template,
// not the installed copy; reinstalling overwrites it.
//
// Claude Code runs ledger_gate.py as a Stop hook. OpenCode has no stop hook, so
// when a session goes idle this plugin runs the same script with a Stop-shaped
// event, and when it answers "block" sends the reason back into the session as
// the next prompt. The script owns the ledger parsing, the opt-out
// (.keystone/config.json {"ledger_gate": false}), the leftover-ledger rule (a
// ledger last written before the session was created doesn't count; the session's
// created time goes along as keystone_session_start) and the loop guard (it gives
// up after 3 pushes with the ledger unchanged). Skipped for subagent sessions, for
// turns that were aborted or failed (Claude Code skips its Stop hook for those
// too), and under `opencode run`, which exits on idle before a follow-up could
// run. Silent on every error.
import { spawn } from "node:child_process";

const PYTHON = "__KEYSTONE_PYTHON__";
const GATE = "__KEYSTONE_LEDGER_GATE__";
const TIMEOUT_MS = 10000;
const REASON_PREFIX = "Keystone ledger gate:";
const ONE_SHOT = process.argv.slice(2).includes("run");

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

const textOf = (message) =>
  (message?.parts ?? []).filter((p) => p?.type === "text" && typeof p.text === "string").map((p) => p.text).join("");

export const KeystoneLedgerGate = async ({ client, directory, worktree } = {}) => {
  const base = directory || worktree || process.cwd();
  const running = new Set();
  // Sessions whose current turn ended in an abort or error. session.error arrives before
  // session.idle, while the message carrying the error may be saved just after it.
  const failed = new Set();

  async function gate(sessionID) {
    const session = (await client.session.get({ path: { id: sessionID } }))?.data;
    if (!session || session.parentID) return; // subagent sessions report to their parent
    const messages = (await client.session.messages({ path: { id: sessionID } }))?.data ?? [];
    const last = messages.at(-1)?.info;
    if (last?.role !== "assistant" || last.error) return; // aborted or failed: let the user take over
    const user = messages.findLast((m) => m?.info?.role === "user");
    const cwd = session.directory || base;
    const out = await runGate(cwd, {
      session_id: sessionID,
      cwd,
      hook_event_name: "Stop",
      stop_hook_active: textOf(user).startsWith(REASON_PREFIX), // idle again after our own push
      permission_mode: user?.info?.agent === "plan" ? "plan" : "default",
      // ms -> s. Missing: the script falls back to when it first saw this session.
      keystone_session_start: typeof session.time?.created === "number" ? session.time.created / 1000 : undefined,
    });
    if (out?.decision === "block" && typeof out.reason === "string") {
      await client.session.promptAsync({
        path: { id: sessionID },
        body: { agent: user?.info?.agent, model: user?.info?.model, parts: [{ type: "text", text: out.reason }] },
      });
    } else if (typeof out?.systemMessage === "string") {
      await client.tui?.showToast?.({ body: { message: out.systemMessage, variant: "warning" } });
    }
  }

  return {
    event: async ({ event }) => {
      try {
        const id = event?.properties?.sessionID;
        if (ONE_SHOT || typeof id !== "string") return;
        if (event.type === "session.error") return void failed.add(id);
        if (event.type === "session.status" && event.properties.status?.type === "busy") return void failed.delete(id);
        if (event.type !== "session.idle" || failed.has(id) || running.has(id)) return;
        running.add(id);
        try {
          await gate(id);
        } finally {
          running.delete(id);
        }
      } catch {
        // Never let the gate break a session.
      }
    },
  };
};
