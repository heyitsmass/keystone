#!/usr/bin/env python3
"""Check the OpenCode installer end to end: install into a temp project, inspect the output,
exercise the three plugins under node, then uninstall. Stdlib only; needs `node` on PATH.

Asserts:
  - 14 discipline skill folders with SKILL.md, 17 command files (router + 16 under keystone/);
  - no `${CLAUDE_PLUGIN_ROOT}` or `/keystone:` left in any installed file;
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
  - re-running is a no-op, a foreign same-named command is refused without --force;
  - --uninstall leaves nothing behind.
"""
from __future__ import annotations

import json
import os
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

# Drives the installed plugin the way OpenCode does: factory(ctx) -> hooks, then
# hooks["tool.execute.after"](input, output) with output mutated in place.
HOOK_TEST = r"""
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
GATE_TEST = r"""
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
GUARDS_TEST = r"""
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


class CheckFailed(Exception):
    pass


def install(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(INSTALLER), *args], capture_output=True, text=True, timeout=120, check=False,
    )


def expect(cond: bool, msg: str, proc: subprocess.CompletedProcess[str] | None = None) -> None:
    if not cond:
        if proc is not None:
            msg += f"\n  exit={proc.returncode}\n  stdout={proc.stdout!r}\n  stderr={proc.stderr!r}"
        raise CheckFailed(msg)


def check(tmp: Path, node: str) -> None:
    project = tmp / "project"
    project.mkdir()
    target = project / ".opencode"

    proc = install("--project", str(project))
    expect(proc.returncode == 0, "install failed", proc)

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
    modules = {}
    for name in ("keystone-slop-scan", "keystone-ledger-gate", "keystone-guards"):
        plugin = target / "plugins" / f"{name}.js"
        expect(plugin.is_file(), f"plugin missing: {plugin}")
        # .mjs copy so node treats it as ESM whatever its version (OpenCode's Bun runtime does that for .js).
        modules[name] = tmp / f"{name}.mjs"
        shutil.copyfile(plugin, modules[name])
        proc = subprocess.run([node, "--check", str(modules[name])], capture_output=True, text=True, timeout=60, check=False)
        expect(proc.returncode == 0, f"node --check failed on {name}.js", proc)
    module = modules["keystone-slop-scan"]

    (project / "sample.py").write_text(SAMPLE, encoding="utf-8")
    env = {**os.environ, "KS_PLUGIN": str(module), "KS_PROJECT": str(project)}
    proc = subprocess.run(
        [node, "--input-type=module", "-e", HOOK_TEST], capture_output=True, text=True, timeout=120, env=env, check=False,
    )
    expect(proc.returncode == 0, "plugin hook test crashed", proc)
    r = json.loads(proc.stdout.strip().splitlines()[-1])
    expect(r["write"].startswith("Wrote file successfully.\n\n") and "B1" in r["write"], f"write: no finding appended: {r['write']!r}")
    expect("B1" in r["patch"], f"apply_patch: no finding appended: {r['patch']!r}")
    expect(r["read"] == "file contents", f"read tool output was changed: {r['read']!r}")
    expect(r["disabled"] == "Edit applied successfully.", f"scan_on_edit=false ignored: {r['disabled']!r}")

    gate_project = tmp / "gate-project"
    (gate_project / ".git").mkdir(parents=True)  # the gate looks for the ledger up to the git root
    env = {**os.environ, "KS_GATE_PLUGIN": str(modules["keystone-ledger-gate"]), "KS_PROJECT": str(gate_project)}
    proc = subprocess.run(
        [node, "--input-type=module", "-e", GATE_TEST], capture_output=True, text=True, timeout=120, env=env, check=False,
    )
    expect(proc.returncode == 0, "ledger-gate plugin test crashed", proc)
    g = json.loads(proc.stdout.strip().splitlines()[-1])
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

    guards_project = tmp / "guards-project"
    (guards_project / ".keystone").mkdir(parents=True)
    (guards_project / ".git").mkdir()
    (guards_project / ".keystone" / "ledger.md").write_text(
        "# Completion ledger\nRequest: track my books\n\n| # | Requirement | Status | Evidence / needs |\n|---|---|---|---|\n"
        "| 1 | Import | done | ran it |\n| 2 | Year export | open | |\n", encoding="utf-8",
    )
    (guards_project / "sloppy.py").write_text(SAMPLE, encoding="utf-8")
    cache = tmp / "cache" / "keystone"  # the guards' per-user cache, kept out of the real one
    env = {**os.environ, "KS_GUARDS_PLUGIN": str(modules["keystone-guards"]), "KS_PROJECT": str(guards_project),
           "KEYSTONE_CACHE_DIR": str(cache)}
    proc = subprocess.run(
        [node, "--input-type=module", "-e", GUARDS_TEST], capture_output=True, text=True, timeout=180, env=env, check=False,
    )
    expect(proc.returncode == 0, "guards plugin test crashed", proc)
    q = json.loads(proc.stdout.strip().splitlines()[-1])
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

    bare = tmp / "bare-project"  # no .keystone/: the guards work from the cache and create nothing in the project
    (bare / ".git").mkdir(parents=True)
    (bare / "sloppy.py").write_text(SAMPLE, encoding="utf-8")
    proc = subprocess.run(
        [node, "--input-type=module", "-e", GUARDS_TEST], capture_output=True, text=True, timeout=180,
        env={**env, "KS_PROJECT": str(bare)}, check=False,
    )
    expect(proc.returncode == 0, "guards plugin test crashed (project without .keystone/)", proc)
    q = json.loads(proc.stdout.strip().splitlines()[-1])
    expect(q["first"] == "file contents" and "failed the same way 3 times" in q["fails"][2] and "context is at ~75%" in q["high"],
           f"guards without .keystone/: expected no ledger reminder, but the loop and context notes: {q!r}")
    expect(not (bare / ".keystone").exists(), "the guards created .keystone/ in a project that had none")
    expect(len(list(cache.glob("hook-state-*.json"))) == 1, f"expected one cache state file: {list(cache.glob('*'))!r}")

    proc = install("--project", str(project))
    expect(proc.returncode == 0 and "(0 new, 0 updated," in proc.stdout, "re-install was not a no-op", proc)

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
        f"check_opencode: OK ({EXPECTED_SKILLS} skills, {EXPECTED_COMMANDS} commands, no Claude-only refs, "
        "slop-scan plugin scans write/edit/apply_patch, ledger-gate plugin prompts on idle and gives up after 3, "
        "guards plugin: loop guard, context and ledger reminders, compaction context, "
        "no .keystone/ created (cache state), idempotent, refuses foreign files, clean uninstall)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
