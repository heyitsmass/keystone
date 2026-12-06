// keystone slop scanner for OpenCode 2.x (the V2 plugin API).
//
// Template: opencode/install.py fills in the two paths below and writes this
// file to <opencode config>/plugins/keystone-slop-scan.js. Edit the template,
// not the installed copy; reinstalling overwrites it. opencode/v1/ has the
// OpenCode 1.x version.
//
// After a write/edit/patch tool call, runs slop_scan.py --hook on each touched
// file (the same mode the Claude Code hook uses, so it also honors
// .keystone/config.json {"scan_on_edit": false}) and appends any findings to
// the tool result the model reads. An edit made from Code Mode (inside the
// `execute` tool) gets its findings on the next tool result the model reads,
// usually that `execute` call's. Silent on every error: a missing python, a
// timeout or bad output never breaks the edit. No dependencies: OpenCode
// accepts a default export of { id, setup } without @opencode/plugin.
import { spawn } from "node:child_process";
import path from "node:path";

const PYTHON = "__KEYSTONE_PYTHON__";
const SCANNER = "__KEYSTONE_SCANNER__";
const TIMEOUT_MS = 15000;
const MAX_FILES = 10;
const EDIT_TOOLS = new Set(["write", "edit", "multiedit", "patch", "apply_patch"]);
const PATCH_FILE_RE = /^\*\*\* (?:Add File|Update File|Move to): (.+)$/gm;

// Files a tool call created or changed, as absolute paths.
function touchedFiles(input, metadata, base) {
  const found = [];
  const own = [input?.path, input?.filePath, input?.file_path].find((p) => typeof p === "string" && p);
  if (own) found.push(own);
  if (Array.isArray(metadata?.files)) {
    // edit and patch report {file, status, ...} per file (filePath/movePath/type in older shapes).
    for (const f of metadata.files) {
      const p = f?.movePath ?? f?.file ?? f?.filePath;
      if (f?.status !== "deleted" && f?.type !== "delete" && typeof p === "string") found.push(p);
    }
  } else if (typeof input?.patchText === "string") {
    for (const m of input.patchText.matchAll(PATCH_FILE_RE)) found.push(m[1].trim());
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
  id: "keystone-slop-scan",
  async setup(ctx) {
    const base = ctx?.location?.directory || process.cwd();
    const deferred = new Map(); // sessionID -> findings from Code Mode edits, for the next result the model reads

    await ctx.tool.hook("execute.after", async (event) => {
      try {
        if (event?.status !== "completed") return;
        const id = typeof event.sessionID === "string" ? event.sessionID : "";
        const blocks = [];
        if (EDIT_TOOLS.has(event.tool)) {
          const files = touchedFiles(event.input, event.result?.metadata, base);
          const notes = await Promise.all(files.map((f) => scanFile(base, event.tool, f))); // keystone: ignore (capped at MAX_FILES)
          notes.forEach((note, i) => {
            if (!note) return;
            blocks.push(files.length > 1 ? `${path.relative(base, files[i]) || files[i]}: ${note}` : note);
          });
        }
        if (event.codemode) {
          // Code Mode's JavaScript gets this result, not the model: hold the findings for the next one it reads.
          if (blocks.length) deferred.set(id, [...(deferred.get(id) ?? []), ...blocks]);
          return;
        }
        const all = [...(deferred.get(id) ?? []), ...blocks];
        if (!all.length) return;
        const next = withNote(event.result, all.join("\n\n"));
        if (!next) return;
        deferred.delete(id);
        event.result = next;
      } catch {
        // Never let the scanner break an edit.
      }
    });
  },
};
