#!/usr/bin/env python3
"""Check the OpenCode installer end to end: install into a temp project, inspect the output,
exercise the slop-scan plugin under node, then uninstall. Stdlib only; needs `node` on PATH.

Asserts:
  - 13 discipline skill folders with SKILL.md, 16 command files (router + 15 under keystone/);
  - no `${CLAUDE_PLUGIN_ROOT}` or `/keystone:` left in any installed file;
  - the plugin file exists and passes `node --check`, and its tool.execute.after hook appends
    scanner findings for write/edit/apply_patch, ignores other tools and honors scan_on_edit=false;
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
EXPECTED_SKILLS = 13
EXPECTED_COMMANDS = 16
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

    plugin = target / "plugins" / "keystone-slop-scan.js"
    expect(plugin.is_file(), f"plugin missing: {plugin}")
    # .mjs copy so node treats it as ESM whatever its version (OpenCode's Bun runtime does that for .js).
    module = tmp / "keystone-slop-scan.mjs"
    shutil.copyfile(plugin, module)
    proc = subprocess.run([node, "--check", str(module)], capture_output=True, text=True, timeout=60, check=False)
    expect(proc.returncode == 0, "node --check failed on the plugin", proc)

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
        "plugin passes node --check and scans write/edit/apply_patch, idempotent, refuses foreign files, clean uninstall)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
