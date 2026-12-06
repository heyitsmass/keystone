// keystone slop scanner for OpenCode.
//
// Template: opencode/install.py fills in the two paths below and writes this
// file to <opencode config>/plugins/keystone-slop-scan.js. Edit the template,
// not the installed copy; reinstalling overwrites it.
//
// After a write/edit/apply_patch tool call, runs slop_scan.py --hook on each
// touched file (the same mode the Claude Code hook uses, so it also honors
// .keystone/config.json {"scan_on_edit": false}) and appends any findings to
// the tool output the model reads. Silent on every error: a missing python, a
// timeout or bad output never breaks the edit.
import { spawn } from "node:child_process";
import path from "node:path";

const PYTHON = "__KEYSTONE_PYTHON__";
const SCANNER = "__KEYSTONE_SCANNER__";
const TIMEOUT_MS = 15000;
const MAX_FILES = 10;
const EDIT_TOOLS = new Set(["write", "edit", "multiedit", "apply_patch", "patch"]);
const PATCH_FILE_RE = /^\*\*\* (?:Add File|Update File|Move to): (.+)$/gm;

// Files a tool call created or changed, as absolute paths.
function touchedFiles(args, metadata, base) {
  const found = [];
  if (typeof args?.filePath === "string") found.push(args.filePath);
  if (Array.isArray(metadata?.files)) {
    // apply_patch reports {filePath, movePath?, type} per file.
    for (const f of metadata.files) {
      const p = f?.movePath ?? f?.filePath;
      if (f?.type !== "delete" && typeof p === "string") found.push(p);
    }
  } else if (typeof args?.patchText === "string") {
    for (const m of args.patchText.matchAll(PATCH_FILE_RE)) found.push(m[1].trim());
  }
  const abs = found.map((p) => (path.isAbsolute(p) ? p : path.resolve(base, p)));
  return [...new Set(abs)].slice(0, MAX_FILES);
}

// Run the scanner's Claude Code hook mode on one file; resolve to its message or "".
function scanFile(cwd, toolName, filePath) {
  return new Promise((resolve) => {
    let child;
    try {
      child = spawn(PYTHON, [SCANNER, "--hook"], { cwd, stdio: ["pipe", "pipe", "ignore"], windowsHide: true });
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
    const event = { cwd, hook_event_name: "PostToolUse", tool_name: toolName, tool_input: { file_path: filePath } };
    child.stdin.end(JSON.stringify(event));
  });
}

export const KeystoneSlopScan = async ({ directory, worktree } = {}) => {
  const base = directory || worktree || process.cwd();
  return {
    "tool.execute.after": async (input, output) => {
      try {
        if (!EDIT_TOOLS.has(input?.tool) || typeof output?.output !== "string") return;
        const files = touchedFiles(input.args, output.metadata, base);
        if (files.length === 0) return;
        const notes = await Promise.all(files.map((f) => scanFile(base, input.tool, f))); // keystone: ignore (capped at MAX_FILES)
        const blocks = [];
        notes.forEach((note, i) => {
          if (!note) return;
          blocks.push(files.length > 1 ? `${path.relative(base, files[i]) || files[i]}: ${note}` : note);
        });
        if (blocks.length) output.output += "\n\n" + blocks.join("\n\n");
      } catch {
        // Never let the scanner break an edit.
      }
    },
  };
};
