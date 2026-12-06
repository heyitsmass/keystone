#!/usr/bin/env python3
"""Check the OpenCode installer end to end: install into a temp project, inspect the output,
exercise both plugins under node, then uninstall. Stdlib only; needs `node` on PATH.

Asserts:
  - 14 discipline skill folders with SKILL.md, 17 command files (router + 16 under keystone/);
  - no `${CLAUDE_PLUGIN_ROOT}` or `/keystone:` left in any installed file;
  - the slop-scan plugin passes `node --check`, and its tool.execute.after hook appends
    scanner findings for write/edit/apply_patch, ignores other tools and honors scan_on_edit=false;
  - the ledger-gate plugin passes `node --check`, and on session.idle (driven with a fake client)
    prompts the session with the open rows, stays quiet without a ledger, for a ledger older
    than the session, for subagent sessions, after an aborted turn, in plan mode and for other
    events, and gives up with a toast after 3 pushes with the ledger unchanged;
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

    expect((target / "keystone" / "scripts" / "ledger_gate.py").is_file(), "ledger_gate.py not installed")
    modules = {}
    for name in ("keystone-slop-scan", "keystone-ledger-gate"):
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
        "idempotent, refuses foreign files, clean uninstall)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
