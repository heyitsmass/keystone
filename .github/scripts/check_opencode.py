#!/usr/bin/env python3
"""Check the OpenCode installer end to end: install into a temp project, inspect the output,
exercise the three plugins under node (the OpenCode 1.x set, then the 2.x set), then uninstall.
Stdlib only; needs `node` on PATH.

Asserts:
  - 14 discipline skill folders with SKILL.md, 17 command files (router + 16 under keystone/);
  - no `${CLAUDE_PLUGIN_ROOT}` or `/keystone:` left in any installed file;
  OpenCode 1.x set (--opencode-version 1; legacy plugin API, driven with a fake client):
  - the slop-scan plugin passes `node --check`, and its tool.execute.after hook appends
    scanner findings for write/edit/apply_patch, ignores other tools and honors scan_on_edit=false;
  - the ledger-gate plugin passes `node --check`, and on session.idle (driven with a fake client)
    prompts the session with the open rows, stays quiet without a ledger, for a ledger older
    than the session, for subagent sessions, after an aborted turn, in plan mode and for other
    events, and gives up with a toast after 3 pushes with the ledger unchanged;
  - the guards plugin passes `node --check`, and (driven with a fake client) appends the startup
    ledger reminder to a session's first tool result, the loop-guard note to the 3rd identical
    bash failure only, the context reminder once when the tracked usage reaches 70% of the
    model's limit, puts the open rows into the compaction prompt and the compacted reminder on
    the next tool result, re-arms the context reminder after compaction, skips subagent sessions
    and leaves edits unscanned (the slop-scan plugin's job);
  OpenCode 2.x set (--opencode-version 2 over the 1.x install, which updates just the 3 plugin
  files; V2 API, each plugin's default { id, setup } run against a fake ctx that records the
  hooks it registers and feeds it tool calls, session hooks and events):
  - every plugin passes `node --check` and imports nothing but node: builtins;
  - slop scan: execute.after adds the findings to the result content for write/edit/patch,
    leaves other tools and failed calls alone, moves findings from a Code Mode call to the
    next result the model reads, honors scan_on_edit=false;
  - ledger gate: the experimental.idle hook prompts the session (ctx.session.prompt) with the
    open rows, stays quiet without a ledger, for a ledger older than the session, for subagent
    sessions, while a background subagent runs, in plan mode (agent from the context hook),
    stops after 3 pushes with the ledger unchanged, and pushes again after a real user prompt;
  - guards: the same notes as 1.x on the tool result content, with usage from
    session.step.ended events and the limit from ctx.model.list; the compaction hook gets the
    open rows as a system part; Code Mode calls defer their notes; cleanup ends the event
    subscription;
  - re-running is a no-op; without --opencode-version the set follows `opencode --version`
    (1.x and 0.x -> 1, 2.x and newer -> 2, missing or unreadable -> 2);
  - a foreign same-named command is refused without --force; --uninstall leaves nothing behind.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = ROOT / "opencode" / "install.py"
EXPECTED_SKILLS = 14
EXPECTED_COMMANDS = 17
FORBIDDEN = (b"${CLAUDE_PLUGIN_ROOT}", b"/keystone:")
SAMPLE = "def f():\n    try:\n        return 1 / 0\n    except:\n        pass\n"  # bare except: rule B1
PLUGIN_NAMES = ("keystone-slop-scan", "keystone-ledger-gate", "keystone-guards")
IMPORT_RE = re.compile(r"^\s*import\b[^;]*?[\"']([^\"']+)[\"']", re.M)

# Drives the installed plugin the way OpenCode does: factory(ctx) -> hooks, then
# hooks["tool.execute.after"](input, output) with output mutated in place.
V1_SCAN_TEST = r"""
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
const { KeystoneSlopScan } = await import(pathToFileURL(process.env.KS_PLUGIN).href);
const dir = process.env.KS_PROJECT;
const sample = path.join(dir, "sample.py");
const after = (await KeystoneSlopScan({ directory: dir, worktree: dir }))["tool.execute.after"];
const call = async (tool, args, output, metadata = {}) => {
  const out = { title: "", output, metadata };
  await after({ tool, sessionID: "s", callID: "c", args }, out);
  return out.output;
};
const r = {};
r.write = await call("write", { filePath: sample, content: "" }, "Wrote file successfully.");
r.patch = await call("apply_patch", { patchText: "" }, "Success.", { files: [{ filePath: sample, type: "update" }] });
r.read = await call("read", { filePath: sample }, "file contents");
fs.mkdirSync(path.join(dir, ".keystone"), { recursive: true });
fs.writeFileSync(path.join(dir, ".keystone", "config.json"), '{"scan_on_edit": false}');
r.disabled = await call("edit", { filePath: sample }, "Edit applied successfully.");
console.log(JSON.stringify(r));
"""

# Drives the installed ledger-gate plugin with a fake OpenCode client: event({event}) on
# session.idle, recording what it sends back through client.session.promptAsync / client.tui.showToast.
V1_GATE_TEST = r"""
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
const { KeystoneLedgerGate } = await import(pathToFileURL(process.env.KS_GATE_PLUGIN).href);
const dir = process.env.KS_PROJECT;
const ledger = path.join(dir, ".keystone", "ledger.md");
const sent = [];
const toasts = [];
let session = {};
let history = [];
const client = {
  session: {
    // Created a minute ago, before the test writes the ledger, unless a case overrides it.
    get: async ({ path: p }) => ({ data: { id: p.id, directory: dir, time: { created: Date.now() - 60000 }, ...session } }),
    messages: async () => ({ data: history }),
    promptAsync: async (req) => { sent.push(req); return { data: undefined }; },
  },
  tui: { showToast: async (req) => { toasts.push(req); return { data: true }; } },
};
const user = (text, agent = "build") => ({ info: { role: "user", agent, model: { providerID: "p", modelID: "m" } }, parts: [{ type: "text", text }] });
const assistant = (error) => ({ info: { role: "assistant", ...(error ? { error } : {}) }, parts: [{ type: "text", text: "Remaining gaps: ..." }] });
const hooks = await KeystoneLedgerGate({ client, directory: dir, worktree: dir });
const idle = async (id = "ses_1") => {
  const before = sent.length;
  await hooks.event({ event: { type: "session.idle", properties: { sessionID: id } } });
  return sent.length > before ? sent.at(-1) : null;
};
const r = {};
history = [user("build the tracker"), assistant()];
r.noLedger = await idle();
fs.mkdirSync(path.dirname(ledger), { recursive: true });
fs.writeFileSync(ledger, "| # | Requirement | Status | Evidence / needs |\n|---|---|---|---|\n| 1 | Import | done | ran it |\n| 2 | Year export | open | |\n");
await hooks.event({ event: { type: "session.status", properties: { sessionID: "ses_1", status: { type: "idle" } } } });
r.otherEvent = sent.length;
session = { time: { created: Date.now() + 60000 } }; // a session created after the ledger was written
r.stale = await idle("ses_later");
session = { parentID: "ses_0" };
r.child = await idle("ses_child");
session = {};
history = [user("build the tracker"), assistant({ name: "MessageAbortedError", data: {} })];
r.aborted = await idle();
// Abort race: session.error arrives before idle, the saved message doesn't carry the error yet.
history = [user("build the tracker"), assistant()];
await hooks.event({ event: { type: "session.error", properties: { sessionID: "ses_1", error: { name: "MessageAbortedError" } } } });
r.abortRace = [await idle(), await idle()];
await hooks.event({ event: { type: "session.status", properties: { sessionID: "ses_1", status: { type: "busy" } } } });
history = [user("plan it", "plan"), assistant()];
r.plan = await idle();
history = [user("build the tracker"), assistant()];
const first = await idle();
r.first = first && { text: first.body.parts[0].text, agent: first.body.agent, model: first.body.model, id: first.path.id };
const pushes = [first];
for (let i = 0; i < 3; i++) {
  // The session idles again after answering the gate's own prompt, with the ledger untouched.
  history = [user("build the tracker"), assistant(), user(pushes.at(-1)?.body.parts[0].text ?? ""), assistant()];
  pushes.push(await idle());
}
r.pushes = pushes.map((p) => (p ? "prompt" : "none"));
r.toasts = toasts.map((t) => t.body.message);
console.log(JSON.stringify(r));
"""


# Drives the installed guards plugin with a fake OpenCode client: tool.execute.after for bash
# and read calls, message.updated events carrying token usage, experimental.chat.system.transform
# carrying the model's limit, and experimental.session.compacting.
V1_GUARDS_TEST = r"""
import { pathToFileURL } from "node:url";
const { KeystoneGuards } = await import(pathToFileURL(process.env.KS_GUARDS_PLUGIN).href);
const dir = process.env.KS_PROJECT;
let parent = {};
const client = { session: { get: async ({ path: p }) => ({ data: { id: p.id, directory: dir, ...parent } }) } };
const hooks = await KeystoneGuards({ client, directory: dir, worktree: dir });
const after = hooks["tool.execute.after"];
const call = async (id, tool, args, output, metadata = {}) => {
  const out = { title: "", output, metadata };
  await after({ tool, sessionID: id, callID: "c", args }, out);
  return out.output;
};
const fail = (id) => call(id, "bash", { command: 'python -c "import nonexistent_mod_xyz"' },
  "Traceback (most recent call last):\nModuleNotFoundError: No module named 'nonexistent_mod_xyz'\n", { exit: 1 });
const tokens = (id, input) => hooks.event({ event: { type: "message.updated", properties: { info: {
  id: "m", role: "assistant", sessionID: id, modelID: "big-pickle", tokens: { input, output: 10, reasoning: 0, cache: { read: 0, write: 0 } } } } } });
const r = {};
r.first = await call("ses_1", "read", { filePath: "a.txt" }, "file contents");
r.fails = [await fail("ses_1"), await fail("ses_1"), await fail("ses_1"), await fail("ses_1")];
r.ok = await call("ses_1", "bash", { command: "echo hi" }, "hi\n", { exit: 0 });
r.edit = await call("ses_1", "write", { filePath: dir + "/sloppy.py", content: "" }, "Wrote file successfully.");
await hooks["experimental.chat.system.transform"]({ sessionID: "ses_1", model: { id: "big-pickle", limit: { context: 200000, output: 32000 } } }, { system: ["x"] });
await tokens("ses_1", 100000);
r.half = await call("ses_1", "read", { filePath: "a.txt" }, "file contents");
await tokens("ses_1", 150000);
r.high = await call("ses_1", "read", { filePath: "a.txt" }, "file contents");
await tokens("ses_1", 151000);
r.again = await call("ses_1", "read", { filePath: "a.txt" }, "file contents");
const compacting = { context: [], prompt: undefined };
await hooks["experimental.session.compacting"]({ sessionID: "ses_1" }, compacting);
r.compactContext = compacting.context;
r.afterCompact = await call("ses_1", "read", { filePath: "a.txt" }, "file contents");
await tokens("ses_1", 150000);
r.rearmed = await call("ses_1", "read", { filePath: "a.txt" }, "file contents");
parent = { parentID: "ses_1" };
r.childFirst = await call("ses_child", "read", { filePath: "a.txt" }, "file contents");
const childCompacting = { context: [] };
await hooks["experimental.session.compacting"]({ sessionID: "ses_child" }, childCompacting);
r.childCompact = childCompacting.context;
console.log(JSON.stringify(r));
"""

# ---- OpenCode 2.x (V2 plugin API) -------------------------------------------------------------
# Each v2 plugin default-exports { id, setup(ctx) }. The fake ctx below records the hooks setup
# registers (ctx.tool.hook / ctx.session.hook), serves ctx.session.get / ctx.model.list, records
# ctx.session.prompt, and feeds ctx.event.subscribe from a queue, the way OpenCode 2.4 does.
V2_FAKE_CTX = r"""
const hooks = {};
const prompts = [];
const queue = [];
const subscriptions = [];
let wake;
let parent = {};
const dir = process.env.KS_PROJECT;
const registration = { dispose: async () => {} };
const ctx = {
  location: { directory: dir },
  tool: { hook: async (name, cb) => { hooks[`tool.${name}`] = cb; return registration; } },
  session: {
    hook: async (name, cb) => { hooks[`session.${name}`] = cb; return registration; },
    get: async ({ sessionID }) => ({ id: sessionID, time: { created: Date.now() - 60000 }, location: { directory: dir }, ...parent }),
    prompt: async (req) => {
      prompts.push(req);
      await hooks["session.prompt"]?.({ sessionID: req.sessionID, messageID: "msg_p", prompt: { text: req.text }, delivery: "steer" });
      return { id: "msg_p", sessionID: req.sessionID, type: "user", payload: { text: req.text }, delivery: "steer" };
    },
  },
  model: { list: async () => ({ location: { directory: dir }, data: [{ id: "big-pickle", providerID: "opencode", limit: { context: 200000, output: 32000 } }] }) },
  event: {
    subscribe: ({ types, signal } = {}) => {
      const sub = { types, ended: false };
      subscriptions.push(sub);
      const release = () => { const w = wake; wake = undefined; w?.(); };
      signal?.addEventListener("abort", release);
      return {
        [Symbol.asyncIterator]() {
          return {
            next: () => new Promise((resolve) => {
              const pull = () => {
                if (signal?.aborted) { sub.ended = true; return resolve({ done: true, value: undefined }); }
                const e = queue.shift();
                if (e) return resolve({ done: false, value: e });
                wake = pull;
              };
              pull();
            }),
            return: async () => { sub.ended = true; return { done: true, value: undefined }; },
          };
        },
      };
    },
  },
};
const tick = () => new Promise((r) => setTimeout(r, 30));
const emit = async (event) => { queue.push(event); const w = wake; wake = undefined; w?.(); await tick(); };
// One tool call through execute.after; resolves to the text the model would read.
const call = async (id, tool, input, result, extra = {}) => {
  const event = { tool, sessionID: id, agent: "build", messageID: "msg_a", id: "call_1", codemode: !!extra.codemode, input, status: "completed", result };
  await hooks["tool.execute.after"](event);
  const c = event.result.content;
  return typeof c === "string" ? c : c.map((p) => p.text).join("\n\n");
};
const textResult = (text, metadata) => ({ output: text, content: [{ type: "text", text }], ...(metadata ? { metadata } : {}) });
const plugin = (await import(pathToFileURL(process.env.KS_PLUGIN).href)).default;
const cleanup = await plugin.setup(ctx);
"""

V2_SCAN_TEST = r"""
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
""" + V2_FAKE_CTX + r"""
const r = { id: plugin.id, registered: Object.keys(hooks).sort() };
const sample = path.join(dir, "sample.py");
r.write = await call("ses_1", "write", { path: "sample.py", content: "" }, textResult("Created file successfully: sample.py"));
r.edit = await call("ses_1", "edit", { path: sample, oldString: "a", newString: "b" },
  textResult("Edited sample.py (1 replacement)", { files: [{ file: "sample.py", status: "modified", additions: 1, deletions: 1 }] }));
r.patch = await call("ses_1", "patch", { patchText: "*** Begin Patch\n*** Update File: sample.py\n@@\n-a\n+b\n*** End Patch" },
  textResult("Success.", { files: [{ file: "sample.py", status: "modified" }] }));
r.read = await call("ses_1", "read", { path: "sample.py" }, textResult("file contents"));
const failed = { tool: "write", sessionID: "ses_1", codemode: false, input: { path: "sample.py" }, status: "error", error: { message: "denied" } };
await hooks["tool.execute.after"](failed);
r.failed = failed.result === undefined && failed.error.message === "denied";
// From Code Mode the model reads the `execute` result, not the inner call's.
r.codemode = await call("ses_1", "write", { path: "sample.py", content: "" }, textResult("Created file successfully: sample.py"), { codemode: true });
r.codemodeNext = await call("ses_1", "execute", { code: "await write(...)" }, textResult("done"));
r.codemodeAfter = await call("ses_1", "read", { path: "sample.py" }, textResult("file contents"));
fs.mkdirSync(path.join(dir, ".keystone"), { recursive: true });
fs.writeFileSync(path.join(dir, ".keystone", "config.json"), '{"scan_on_edit": false}');
r.disabled = await call("ses_1", "edit", { path: "sample.py" }, textResult("Edited sample.py (1 replacement)"));
r.cleanup = typeof cleanup;
console.log(JSON.stringify(r));
"""

V2_GATE_TEST = r"""
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
""" + V2_FAKE_CTX + r"""
const ledger = path.join(dir, ".keystone", "ledger.md");
const user = (id, text) => hooks["session.prompt"]({ sessionID: id, messageID: "msg_u", prompt: { text }, delivery: "steer" });
const request = (id, agent = "build") => hooks["session.context"]({ sessionID: id, agent, model: { id: "big-pickle", providerID: "opencode" }, system: [], messages: [], options: {}, tools: {} });
const idle = async (id = "ses_1", background = []) => {
  const before = prompts.length;
  await hooks["session.experimental.idle"]({ sessionID: id, background });
  return prompts.length > before ? prompts.at(-1) : null;
};
const r = { id: plugin.id, registered: Object.keys(hooks).sort() };
await user("ses_1", "build the tracker");
await request("ses_1");
r.noLedger = await idle();
fs.mkdirSync(path.dirname(ledger), { recursive: true });
fs.writeFileSync(ledger, "| # | Requirement | Status | Evidence / needs |\n|---|---|---|---|\n| 1 | Import | done | ran it |\n| 2 | Year export | open | |\n");
await user("ses_1", "build the tracker");
await request("ses_1");
r.otherHooks = prompts.length;
parent = { time: { created: Date.now() + 60000 } }; // a session created after the ledger was written
r.stale = await idle("ses_later");
parent = { parentID: "ses_0" };
r.child = await idle("ses_child");
parent = {};
r.subagentRunning = await idle("ses_1", [{ kind: "subagent", sessionID: "ses_1", childSessionID: "ses_c", agent: "explore", description: "look around" }]);
await user("ses_plan", "plan it");
await request("ses_plan", "plan");
r.plan = await idle("ses_plan");
// A background shell (a dev server, say) is not delegated work: the gate still pushes.
const first = await idle("ses_1", [{ kind: "shell", sessionID: "ses_1", shellID: "sh_1", command: "npm run dev" }]);
r.first = first && { text: first.text, id: first.sessionID };
const pushes = [first];
for (let i = 0; i < 3; i++) pushes.push(await idle()); // idle again after answering the gate's own prompt
r.pushes = pushes.map((p) => (p ? "prompt" : "none"));
await user("ses_1", "now finish the export"); // the user's own prompt starts a new run of pushes
r.afterUser = (await idle()) ? "prompt" : "none";
console.log(JSON.stringify(r));
"""

V2_GUARDS_TEST = r"""
import { pathToFileURL } from "node:url";
""" + V2_FAKE_CTX + r"""
const tb = "Traceback (most recent call last):\nModuleNotFoundError: No module named 'nonexistent_mod_xyz'\n";
const shellResult = (output, exit) => ({
  output: { exitCode: exit, wallTimeSeconds: 0.1, output },
  content: [{ type: "text", text: output }, ...(exit ? [{ type: "text", text: `Exit code: ${exit}` }] : [])],
  metadata: { status: "completed", truncated: false, exit },
});
const fail = (id) => call(id, "shell", { command: 'python -c "import nonexistent_mod_xyz"' }, shellResult(tb, 1));
const read = (id, extra) => call(id, "read", { path: "a.txt" }, textResult("file contents"), extra);
const step = (id, input) => emit({ type: "session.step.ended", data: { sessionID: id, assistantMessageID: "msg_a", finish: "tool-calls", cost: 0,
  tokens: { input, output: 10, reasoning: 0, cache: { read: 0, write: 0 } } } });
const model = { id: "big-pickle", providerID: "opencode", variant: "default" };
const request = (id) => hooks["session.context"]({ sessionID: id, agent: "build", model, system: [], messages: [], options: {}, tools: {} });
const r = { id: plugin.id, registered: Object.keys(hooks).sort(), subscribed: subscriptions.map((s) => s.types) };
r.first = await read("ses_1");
r.fails = [await fail("ses_1"), await fail("ses_1"), await fail("ses_1"), await fail("ses_1")];
r.ok = await call("ses_1", "shell", { command: "echo hi" }, shellResult("hi\n", 0));
r.edit = await call("ses_1", "write", { path: "sloppy.py", content: "" }, textResult("Wrote file successfully: sloppy.py"));
await request("ses_1");
await step("ses_1", 100000);
r.half = await read("ses_1");
await step("ses_1", 150000);
r.high = await read("ses_1");
await step("ses_1", 151000);
r.again = await read("ses_1");
const compacting = { sessionID: "ses_1", agent: "build", model, system: [], messages: [], options: {}, tools: {} };
await hooks["session.compaction"](compacting);
r.compactSystem = compacting.system.map((p) => p.text);
r.afterCompact = await read("ses_1");
await emit({ type: "session.compaction.ended", data: { sessionID: "ses_1", reason: "auto", text: "summary" } });
await step("ses_1", 150000);
r.rearmed = await read("ses_1");
parent = { parentID: "ses_1" };
r.childFirst = await read("ses_child");
const childCompacting = { sessionID: "ses_child", agent: "build", model, system: [], messages: [], options: {}, tools: {} };
await hooks["session.compaction"](childCompacting);
r.childCompact = childCompacting.system;
parent = {};
// A session whose first call comes from Code Mode: the note waits for the result the model reads.
r.codemodeFirst = await read("ses_cm", { codemode: true });
r.codemodeNext = await call("ses_cm", "execute", { code: "await read(...)" }, textResult("done"));
await cleanup?.();
await tick();
r.unsubscribed = subscriptions.every((s) => s.ended);
console.log(JSON.stringify(r));
"""


class CheckFailed(Exception):
    pass


def install(*args: str, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(INSTALLER), *args], capture_output=True, text=True, timeout=120, check=False, env=env,
    )


def expect(cond: bool, msg: str, proc: subprocess.CompletedProcess[str] | None = None) -> None:
    if not cond:
        if proc is not None:
            msg += f"\n  exit={proc.returncode}\n  stdout={proc.stdout!r}\n  stderr={proc.stderr!r}"
        raise CheckFailed(msg)


def run_node(node: str, script: str, env: dict, what: str) -> dict:
    proc = subprocess.run(
        [node, "--input-type=module", "-e", script], capture_output=True, text=True, timeout=180, env=env, check=False,
    )
    expect(proc.returncode == 0, f"{what} crashed", proc)
    return json.loads(proc.stdout.strip().splitlines()[-1])


def copy_plugins(target: Path, dest: Path, node: str) -> dict[str, Path]:
    """The installed plugins as .mjs copies (node treats them as ESM whatever its version; OpenCode's
    Bun runtime does that for .js), each one through `node --check`."""
    dest.mkdir()
    modules = {}
    for name in PLUGIN_NAMES:
        plugin = target / "plugins" / f"{name}.js"
        expect(plugin.is_file(), f"plugin missing: {plugin}")
        modules[name] = dest / f"{name}.mjs"
        shutil.copyfile(plugin, modules[name])
        proc = subprocess.run([node, "--check", str(modules[name])], capture_output=True, text=True, timeout=60, check=False)
        expect(proc.returncode == 0, f"node --check failed on {dest.name}/{name}.js", proc)
    return modules


def guards_projects(tmp: Path, tag: str) -> tuple[Path, Path]:
    """A project with an open ledger in .keystone/, and a bare one; both with a sloppy file."""
    guards_project = tmp / f"guards-project-{tag}"
    (guards_project / ".keystone").mkdir(parents=True)
    (guards_project / ".git").mkdir()
    (guards_project / ".keystone" / "ledger.md").write_text(
        "# Completion ledger\nRequest: track my books\n\n| # | Requirement | Status | Evidence / needs |\n|---|---|---|---|\n"
        "| 1 | Import | done | ran it |\n| 2 | Year export | open | |\n", encoding="utf-8",
    )
    (guards_project / "sloppy.py").write_text(SAMPLE, encoding="utf-8")
    bare = tmp / f"bare-project-{tag}"  # no .keystone/: the guards work from the cache and create nothing in the project
    (bare / ".git").mkdir(parents=True)
    (bare / "sloppy.py").write_text(SAMPLE, encoding="utf-8")
    return guards_project, bare


def check_v1_plugins(tmp: Path, node: str, project: Path, modules: dict[str, Path]) -> None:
    (project / "sample.py").write_text(SAMPLE, encoding="utf-8")
    env = {**os.environ, "KS_PLUGIN": str(modules["keystone-slop-scan"]), "KS_PROJECT": str(project)}
    r = run_node(node, V1_SCAN_TEST, env, "1.x slop-scan plugin test")
    expect(r["write"].startswith("Wrote file successfully.\n\n") and "B1" in r["write"], f"write: no finding appended: {r['write']!r}")
    expect("B1" in r["patch"], f"apply_patch: no finding appended: {r['patch']!r}")
    expect(r["read"] == "file contents", f"read tool output was changed: {r['read']!r}")
    expect(r["disabled"] == "Edit applied successfully.", f"scan_on_edit=false ignored: {r['disabled']!r}")

    gate_project = tmp / "gate-project-v1"
    (gate_project / ".git").mkdir(parents=True)  # the gate looks for the ledger up to the git root
    env = {**os.environ, "KS_GATE_PLUGIN": str(modules["keystone-ledger-gate"]), "KS_PROJECT": str(gate_project)}
    g = run_node(node, V1_GATE_TEST, env, "1.x ledger-gate plugin test")
    expect(g["noLedger"] is None, f"ledger gate prompted without a ledger: {g['noLedger']!r}")
    expect(g["otherEvent"] == 0, "ledger gate reacted to an event other than session.idle")
    expect(g["stale"] is None, "ledger gate prompted a session created after the ledger was last written")
    expect(g["child"] is None, "ledger gate prompted a subagent session")
    expect(g["aborted"] is None, "ledger gate prompted after an aborted turn")
    expect(g["abortRace"] == [None, None], "ledger gate prompted after session.error (abort before the message saved)")
    expect(g["plan"] is None, "ledger gate prompted in plan mode")
    first = g["first"] or {}
    expect(
        first.get("text", "").startswith("Keystone ledger gate:") and "#2 Year export (open)" in first.get("text", "")
        and first.get("agent") == "build" and first.get("model") == {"providerID": "p", "modelID": "m"}
        and first.get("id") == "ses_1",
        f"ledger gate did not prompt the session with the open row, agent and model: {first!r}",
    )
    expect(g["pushes"] == ["prompt", "prompt", "prompt", "none"], f"expected 3 pushes, then none: {g['pushes']!r}")
    expect(len(g["toasts"]) == 1 and "gave up" in g["toasts"][0], f"expected one give-up toast: {g['toasts']!r}")

    guards_project, bare = guards_projects(tmp, "v1")
    cache = tmp / "cache-v1" / "keystone"  # the guards' per-user cache, kept out of the real one
    env = {**os.environ, "KS_GUARDS_PLUGIN": str(modules["keystone-guards"]), "KS_PROJECT": str(guards_project),
           "KEYSTONE_CACHE_DIR": str(cache)}
    q = run_node(node, V1_GUARDS_TEST, env, "1.x guards plugin test")
    expect(q["first"].startswith("file contents\n\nKeystone: this project's completion ledger") and "#2 Year export (open)" in q["first"],
           f"first tool result: expected the startup ledger reminder: {q['first']!r}")
    plain_fail = "Traceback (most recent call last):\nModuleNotFoundError: No module named 'nonexistent_mod_xyz'\n"
    expect(q["fails"][0] == q["fails"][1] == q["fails"][3] == plain_fail, f"loop guard spoke outside the 3rd failure: {q['fails']!r}")
    expect(q["fails"][2].startswith(plain_fail + "\n\nKeystone: `python -c") and "failed the same way 3 times" in q["fails"][2],
           f"3rd identical bash failure: expected the loop note: {q['fails'][2]!r}")
    expect(q["ok"] == "hi\n" and q["edit"] == "Wrote file successfully.", f"success or edit output changed: {q['ok']!r} {q['edit']!r}")
    expect(q["half"] == "file contents" and q["again"] == "file contents", f"context reminder at 50% or twice: {q['half']!r} {q['again']!r}")
    expect("context is at ~75%" in q["high"] and ".keystone/ledger.md" in q["high"], f"75% of the limit: expected the reminder: {q['high']!r}")
    expect(len(q["compactContext"]) == 1 and "#2 Year export (open)" in q["compactContext"][0],
           f"compaction prompt: expected the open rows: {q['compactContext']!r}")
    expect("Keystone: context was compacted." in q["afterCompact"], f"after compaction: expected the reminder: {q['afterCompact']!r}")
    expect("context is at ~75%" in q["rearmed"], f"after compaction the context reminder should fire again: {q['rearmed']!r}")
    expect(q["childFirst"] == "file contents" and q["childCompact"] == [], f"subagent session got reminders: {q['childFirst']!r} {q['childCompact']!r}")
    expect((guards_project / ".keystone" / "hook-state.json").is_file() and not cache.exists(),
           "a project with .keystone/ should keep the guard state there, not in the cache")

    q = run_node(node, V1_GUARDS_TEST, {**env, "KS_PROJECT": str(bare)}, "1.x guards plugin test (project without .keystone/)")
    expect(q["first"] == "file contents" and "failed the same way 3 times" in q["fails"][2] and "context is at ~75%" in q["high"],
           f"guards without .keystone/: expected no ledger reminder, but the loop and context notes: {q!r}")
    expect(not (bare / ".keystone").exists(), "the guards created .keystone/ in a project that had none")
    expect(len(list(cache.glob("hook-state-*.json"))) == 1, f"expected one cache state file: {list(cache.glob('*'))!r}")


def check_v2_plugins(tmp: Path, node: str, modules: dict[str, Path]) -> None:
    for name, module in modules.items():
        imports = IMPORT_RE.findall(module.read_text(encoding="utf-8"))
        expect(all(i.startswith("node:") for i in imports), f"{name}: the 2.x plugin must need no packages, imports {imports}")

    scan_project = tmp / "scan-project-v2"  # the 1.x test left scan_on_edit=false in the install project
    scan_project.mkdir()
    (scan_project / "sample.py").write_text(SAMPLE, encoding="utf-8")
    env = {**os.environ, "KS_PLUGIN": str(modules["keystone-slop-scan"]), "KS_PROJECT": str(scan_project)}
    r = run_node(node, V2_SCAN_TEST, env, "2.x slop-scan plugin test")
    expect(r["id"] == "keystone-slop-scan" and r["registered"] == ["tool.execute.after"], f"slop-scan: id or hooks: {r['id']!r} {r['registered']!r}")
    expect(r["write"].startswith("Created file successfully: sample.py\n\n") and "B1" in r["write"], f"write: no finding appended: {r['write']!r}")
    expect("B1" in r["edit"] and "B1" in r["patch"], f"edit/patch: no finding appended: {r['edit']!r} {r['patch']!r}")
    expect(r["read"] == "file contents" and r["failed"], f"read result or failed edit was changed: {r['read']!r} {r['failed']!r}")
    expect(r["codemode"] == "Created file successfully: sample.py" and r["codemodeNext"].startswith("done\n\n") and "B1" in r["codemodeNext"]
           and r["codemodeAfter"] == "file contents",
           f"Code Mode edit: findings should go on the next result the model reads, once: {r['codemode']!r} {r['codemodeNext']!r} {r['codemodeAfter']!r}")
    expect(r["disabled"] == "Edited sample.py (1 replacement)", f"scan_on_edit=false ignored: {r['disabled']!r}")

    gate_project = tmp / "gate-project-v2"
    (gate_project / ".git").mkdir(parents=True)
    env = {**os.environ, "KS_PLUGIN": str(modules["keystone-ledger-gate"]), "KS_PROJECT": str(gate_project)}
    g = run_node(node, V2_GATE_TEST, env, "2.x ledger-gate plugin test")
    expect(g["id"] == "keystone-ledger-gate" and g["registered"] == ["session.context", "session.experimental.idle", "session.prompt"],
           f"ledger gate: id or hooks: {g['id']!r} {g['registered']!r}")
    expect(g["noLedger"] is None, f"ledger gate prompted without a ledger: {g['noLedger']!r}")
    expect(g["otherHooks"] == 0, "ledger gate prompted from a hook other than experimental.idle")
    expect(g["stale"] is None, "ledger gate prompted a session created after the ledger was last written")
    expect(g["child"] is None, "ledger gate prompted a subagent session")
    expect(g["subagentRunning"] is None, "ledger gate prompted while a background subagent was running")
    expect(g["plan"] is None, "ledger gate prompted in plan mode")
    first = g["first"] or {}
    expect(first.get("text", "").startswith("Keystone ledger gate:") and "#2 Year export (open)" in first.get("text", "")
           and first.get("id") == "ses_1", f"ledger gate did not prompt the session with the open row: {first!r}")
    expect(g["pushes"] == ["prompt", "prompt", "prompt", "none"], f"expected 3 pushes, then none: {g['pushes']!r}")
    expect(g["afterUser"] == "prompt", "after the user's own prompt the gate should push again")

    guards_project, bare = guards_projects(tmp, "v2")
    cache = tmp / "cache-v2" / "keystone"
    env = {**os.environ, "KS_PLUGIN": str(modules["keystone-guards"]), "KS_PROJECT": str(guards_project), "KEYSTONE_CACHE_DIR": str(cache)}
    q = run_node(node, V2_GUARDS_TEST, env, "2.x guards plugin test")
    expect(q["id"] == "keystone-guards" and q["registered"] == ["session.compaction", "session.context", "tool.execute.after"]
           and q["subscribed"] == [["session.step.ended", "session.compaction.ended"]],
           f"guards: id, hooks or event subscription: {q['id']!r} {q['registered']!r} {q['subscribed']!r}")
    expect(q["first"].startswith("file contents\n\nKeystone: this project's completion ledger") and "#2 Year export (open)" in q["first"],
           f"first tool result: expected the startup ledger reminder: {q['first']!r}")
    plain_fail = "Traceback (most recent call last):\nModuleNotFoundError: No module named 'nonexistent_mod_xyz'\n\n\nExit code: 1"
    expect(q["fails"][0] == q["fails"][1] == q["fails"][3] == plain_fail, f"loop guard spoke outside the 3rd failure: {q['fails']!r}")
    expect(q["fails"][2].startswith(plain_fail + "\n\nKeystone: `python -c") and "failed the same way 3 times" in q["fails"][2],
           f"3rd identical shell failure: expected the loop note: {q['fails'][2]!r}")
    expect(q["ok"] == "hi\n" and q["edit"] == "Wrote file successfully: sloppy.py", f"success or edit output changed: {q['ok']!r} {q['edit']!r}")
    expect(q["half"] == "file contents" and q["again"] == "file contents", f"context reminder at 50% or twice: {q['half']!r} {q['again']!r}")
    expect("context is at ~75%" in q["high"] and ".keystone/ledger.md" in q["high"], f"75% of the limit: expected the reminder: {q['high']!r}")
    expect(len(q["compactSystem"]) == 1 and q["compactSystem"][0].startswith("Keystone: keep the completion ledger below in the summary")
           and "#2 Year export (open)" in q["compactSystem"][0], f"compaction request: expected the open rows: {q['compactSystem']!r}")
    expect("Keystone: context was compacted." in q["afterCompact"], f"after compaction: expected the reminder: {q['afterCompact']!r}")
    expect("context is at ~75%" in q["rearmed"], f"after compaction the context reminder should fire again: {q['rearmed']!r}")
    expect(q["childFirst"] == "file contents" and q["childCompact"] == [], f"subagent session got reminders: {q['childFirst']!r} {q['childCompact']!r}")
    expect(q["codemodeFirst"] == "file contents" and q["codemodeNext"].startswith("done\n\nKeystone: this project's completion ledger"),
           f"Code Mode call: the reminder should go on the next result the model reads: {q['codemodeFirst']!r} {q['codemodeNext']!r}")
    expect(q["unsubscribed"], "the guards' event subscription outlived the plugin's cleanup")
    expect((guards_project / ".keystone" / "hook-state.json").is_file() and not cache.exists(),
           "a project with .keystone/ should keep the guard state there, not in the cache")

    q = run_node(node, V2_GUARDS_TEST, {**env, "KS_PROJECT": str(bare)}, "2.x guards plugin test (project without .keystone/)")
    expect(q["first"] == "file contents" and "failed the same way 3 times" in q["fails"][2] and "context is at ~75%" in q["high"]
           and q["codemodeNext"] == "done",
           f"guards without .keystone/: expected no ledger reminder, but the loop and context notes: {q!r}")
    expect(not (bare / ".keystone").exists(), "the guards created .keystone/ in a project that had none")
    expect(len(list(cache.glob("hook-state-*.json"))) == 1, f"expected one cache state file: {list(cache.glob('*'))!r}")


def fake_opencode(bin_dir: Path, output: str) -> None:
    """An `opencode` on PATH that only prints `output`, standing in for `opencode --version`."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        (bin_dir / "opencode.cmd").write_text(f"@echo {output}\r\n", encoding="utf-8")
    else:
        script = bin_dir / "opencode"
        script.write_text(f"#!/bin/sh\necho '{output}'\n", encoding="utf-8")
        script.chmod(0o755)


def check_detection(tmp: Path) -> None:
    """Without --opencode-version the plugin set follows `opencode --version`; no opencode, or an
    unreadable version, gets the 2.x set."""
    cases = (("1.19.6", 1), ("opencode v2.4.5", 2), ("0.15.2", 1), ("opencode v3.0.0", 2), ("no version here", 2), (None, 2))
    for i, (output, major) in enumerate(cases):
        bin_dir = tmp / f"fakebin-{i}"
        if output is None:
            bin_dir.mkdir()  # nothing named opencode on PATH
        else:
            fake_opencode(bin_dir, output)
        project = tmp / f"detect-{i}"
        project.mkdir()
        proc = install("--project", str(project), env={**os.environ, "PATH": str(bin_dir)})
        expect(proc.returncode == 0 and f"Plugins for OpenCode {major}.x" in proc.stdout,
               f"`opencode --version` printing {output!r}: expected the {major}.x plugins", proc)
        manifest = json.loads((project / ".opencode" / "keystone" / ".install-manifest.json").read_text(encoding="utf-8"))
        guards = (project / ".opencode" / "plugins" / "keystone-guards.js").read_text(encoding="utf-8")
        expect(manifest.get("opencode") == major and ("export default {" in guards) == (major == 2),
               f"`opencode --version` printing {output!r}: manifest says {manifest.get('opencode')!r}, plugin is the wrong set")


def check(tmp: Path, node: str) -> None:
    project = tmp / "project"
    project.mkdir()
    target = project / ".opencode"

    proc = install("--project", str(project), "--opencode-version", "1")
    expect(proc.returncode == 0 and "Plugins for OpenCode 1.x (--opencode-version 1)" in proc.stdout, "install (1.x) failed", proc)

    skills = sorted(d.name for d in (target / "skills").iterdir() if (d / "SKILL.md").is_file())
    expect(len(skills) == EXPECTED_SKILLS, f"expected {EXPECTED_SKILLS} skills, got {len(skills)}: {skills}")
    commands = sorted(p.relative_to(target / "commands").as_posix() for p in (target / "commands").rglob("*.md"))
    expect(len(commands) == EXPECTED_COMMANDS, f"expected {EXPECTED_COMMANDS} commands, got {len(commands)}: {commands}")
    expect("keystone.md" in commands and "keystone/shape.md" in commands, f"router or /keystone/shape missing: {commands}")

    leftovers = [
        f"{p.relative_to(target).as_posix()}: {token.decode()}"
        for p in sorted(target.rglob("*")) if p.is_file()
        for token in FORBIDDEN if token in p.read_bytes()
    ]
    expect(not leftovers, "Claude Code-only references in installed files:\n  " + "\n  ".join(leftovers))

    for script in ("ledger_gate.py", "keystone_hook.py"):
        expect((target / "keystone" / "scripts" / script).is_file(), f"{script} not installed")
    check_v1_plugins(tmp, node, project, copy_plugins(target, tmp / "plugins-v1", node))

    proc = install("--project", str(project), "--opencode-version", "1")
    expect(proc.returncode == 0 and "(0 new, 0 updated," in proc.stdout, "re-install (1.x) was not a no-op", proc)

    # OpenCode upgraded to 2.x: the same command swaps the three plugins in place.
    proc = install("--project", str(project), "--opencode-version", "2")
    expect(proc.returncode == 0 and f"(0 new, {len(PLUGIN_NAMES)} updated," in proc.stdout and "0 removed)" in proc.stdout,
           "switching to the 2.x plugins should update exactly the plugin files", proc)
    plugins = sorted(p.name for p in (target / "plugins").iterdir())
    expect(plugins == sorted(f"{n}.js" for n in PLUGIN_NAMES), f"plugins/ after the switch: {plugins}")
    check_v2_plugins(tmp, node, copy_plugins(target, tmp / "plugins-v2", node))

    proc = install("--project", str(project), "--opencode-version", "2")
    expect(proc.returncode == 0 and "(0 new, 0 updated," in proc.stdout, "re-install (2.x) was not a no-op", proc)

    check_detection(tmp)

    other = tmp / "other"
    (other / ".opencode" / "commands" / "keystone").mkdir(parents=True)
    foreign = other / ".opencode" / "commands" / "keystone" / "shape.md"
    foreign.write_text("mine\n", encoding="utf-8")
    proc = install("--project", str(other))
    expect(proc.returncode == 1 and "commands/keystone/shape.md" in proc.stderr, "foreign command not refused", proc)
    expect(foreign.read_text(encoding="utf-8") == "mine\n", "foreign command was overwritten without --force")

    proc = install("--project", str(project), "--uninstall")
    expect(proc.returncode == 0, "uninstall failed", proc)
    left = sorted(p.relative_to(project).as_posix() for p in target.rglob("*")) if target.exists() else []
    expect(not target.exists(), f"uninstall left {target} behind: {left}")


def main() -> int:
    node = shutil.which("node")
    if node is None:
        print("check_opencode: FAIL: node is not on PATH", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        try:
            check(Path(tmp), node)
        except CheckFailed as e:
            print(f"check_opencode: FAIL: {e}", file=sys.stderr)
            return 1
    print(
        f"check_opencode: OK ({EXPECTED_SKILLS} skills, {EXPECTED_COMMANDS} commands, no Claude-only refs; "
        "1.x and 2.x plugin sets: slop scan on write/edit/patch, ledger gate prompts on idle and gives up after 3, "
        "guards: loop guard, context and ledger reminders, compaction context, no .keystone/ created (cache state); "
        "1.x -> 2.x swap in place, version detection, idempotent, refuses foreign files, clean uninstall)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
