#!/usr/bin/env python3
"""keystone slop scanner: deterministic detection of mechanical engineering-slop tells.

Rule ids match skills/engineering-taste/references/slop-catalog.md.
Stdlib only. Heuristic by design: findings are leads to confirm, not verdicts.

Usage:
  slop_scan.py PATH [PATH ...] [--format text|json] [--min-severity P3] [--strict]
  slop_scan.py --hook          # Claude Code PostToolUse hook mode (reads hook JSON on stdin)

Suppress a finding by putting `keystone: ignore` in a comment on that line.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable

CODE_EXT = {
    ".py": "py", ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js", ".ts": "js", ".tsx": "js",
    ".go": "go", ".rs": "rs", ".cs": "cs", ".java": "java", ".kt": "java", ".rb": "rb", ".php": "php",
    ".c": "c", ".cc": "c", ".cpp": "c", ".h": "c", ".hpp": "c",
}
MANIFESTS = {"pyproject.toml", "setup.py", "setup.cfg", "tsconfig.json", "package.json", "CMakeLists.txt", "Makefile", "go.mod"}
MANIFEST_SUFFIX = {".csproj", ".fsproj", ".vbproj", ".props"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", ".next", "vendor", "bin", "obj", ".tox", ".mypy_cache"}
SEV_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
MAX_FILE_BYTES = 2_000_000
IGNORE_MARK = "keystone: ignore"


@dataclass
class Finding:
    path: str
    line: int
    rule: str
    severity: str
    message: str
    snippet: str


@dataclass
class Rule:
    rule: str
    severity: str
    langs: frozenset[str] | None  # None = all code languages
    pattern: re.Pattern[str]
    message: str
    skip_tests: bool = False
    context: Callable[[list[str], int], bool] | None = None  # extra predicate on (lines, idx)


def _near(words: re.Pattern[str], radius: int) -> Callable[[list[str], int], bool]:
    def check(lines: list[str], i: int) -> bool:
        lo, hi = max(0, i - radius), min(len(lines), i + radius + 1)
        return any(words.search(l) for l in lines[lo:hi])
    return check


def _next_is_pass(lines: list[str], i: int) -> bool:
    for nxt in lines[i + 1 : i + 4]:
        s = nxt.strip()
        if s:
            return s in {"pass", "...", "continue"} or s.startswith("return None") or s == "return"
    return False


def _no_timeout(lines: list[str], i: int) -> bool:
    window = " ".join(lines[i : i + 4])
    return "timeout" not in window


R = re.compile
I = re.IGNORECASE
PY, JS = frozenset({"py"}), frozenset({"js"})

CODE_RULES: list[Rule] = [
    # B1 swallowed errors
    Rule("B1", "P1", PY, R(r"^\s*except\s*:"), "Bare `except:` catches everything, including KeyboardInterrupt/SystemExit. Catch specific exceptions."),
    Rule("B1", "P1", PY, R(r"^\s*except\b.*:\s*$"), "Exception caught and discarded. Handle it, add context and re-raise, or log deliberately.", context=_next_is_pass),
    Rule("B1", "P1", frozenset({"js", "java", "cs", "php"}), R(r"catch\s*(\([^)]*\))?\s*\{\s*\}"), "Empty catch block swallows the error."),
    Rule("B1", "P1", frozenset({"go"}), R(r"^\s*_\s*(,\s*_)?\s*=\s*\w[\w.]*\(.*\)\s*$"), "Return value (likely an error) discarded with `_ =`."),
    # B2 unbounded I/O
    Rule("B2", "P1", PY, R(r"\brequests\.(get|post|put|patch|delete|head|request)\("), "HTTP call without `timeout=` can hang forever.", context=_no_timeout),
    Rule("B2", "P2", PY, R(r"\burlopen\("), "`urlopen` without a timeout can hang forever.", context=_no_timeout),
    # B3 sleep-based retry
    Rule("B3", "P2", None, R(r"(time\.sleep\(|Thread\.sleep\(|Task\.Delay\(|std::thread::sleep|thread::sleep\(|time\.Sleep\(|setTimeout\()"),  # keystone: ignore
         "Sleep near retry logic: hand-rolled retry? Use a retry library with exponential backoff and jitter.",
         context=_near(R(r"\b(retry|retries|attempt|attempts|backoff)\b", I), 6)),
    # B5 placeholders
    Rule("B5", "P1", None, R(r"\b(TODO|FIXME|XXX|HACK)\b"), "Placeholder marker: implement it or report it as not done."),  # keystone: ignore
    Rule("B5", "P1", PY, R(r"raise\s+NotImplementedError"), "NotImplementedError in shipped code (fine only in abstract base methods)."),
    Rule("B5", "P1", frozenset({"rs"}), R(r"\b(todo|unimplemented)!\("), "`todo!`/`unimplemented!` will panic at runtime."),
    Rule("B5", "P1", frozenset({"cs", "java"}), R(r"throw\s+new\s+(NotImplementedException|UnsupportedOperationException)\(\s*\)"), "Unimplemented stub."),
    # B6 print-as-logging
    Rule("B6", "P3", PY, R(r"^\s*print\("), "print() as logging: use a structured logger (ignore for CLI output).", skip_tests=True),
    Rule("B6", "P3", JS, R(r"\bconsole\.(log|debug)\("), "console.log as logging: use a logger with levels.", skip_tests=True),
    # A2 reinvented wheels
    Rule("A2", "P2", None, R(r"\.split\(\s*['\"],['\"]\s*\)"), "Splitting on commas by hand: use a real CSV parser (quotes and escapes break this)."),
    Rule("A2", "P2", None, R(r"re\.\w+\(\s*r?['\"][^'\"]*<\s*/?\s*(a|div|span|td|tr|p|li|table|html|body)\b", I), "Regex over HTML: use an HTML parser."),
    Rule("A2", "P2", None, R(r"(re\.\w+|new RegExp|Regex)\(.*\\\{.*\\\}"), "Regex over JSON-like text? Parse it with a JSON parser instead."),
    # C3 load-it-all / C7 unbounded caches / C8 unbounded concurrency
    Rule("C3", "P2", PY, R(r"\.(read|readlines)\(\s*\)|\.fetchall\(\s*\)|json\.load\(\s*open\("), "Loads the whole input into memory: stream it (iterate the file, read in chunks, fetchmany/yield_per, ijson) unless size is small and bounded."),
    Rule("C3", "P2", JS, R(r"\breadFileSync\(|\bawait\s+\w+\.(text|json|arrayBuffer)\(\s*\)"), "Loads the whole file/response into memory: use streams (createReadStream, pipeline, response.body) for large or unbounded data."),
    Rule("C3", "P2", frozenset({"cs"}), R(r"File\.(ReadAllText|ReadAllBytes|ReadAllLines)\("), "Loads the whole file: use File.ReadLines, a Stream or PipeReader for large files."),
    Rule("C3", "P2", frozenset({"go"}), R(r"\b(ioutil|os)\.ReadFile\(|io\.ReadAll\("), "Reads everything into memory: stream with bufio/io.Copy for large inputs."),
    Rule("C7", "P2", PY, R(r"@(functools\.)?(cache|lru_cache\(\s*maxsize\s*=\s*None\s*\))\s*$"), "Unbounded memoization: grows forever. Use lru_cache(maxsize=N) or a TTL cache, and never on instance methods."),
    Rule("C8", "P1", PY, R(r"(threading\.)?Thread\(\s*target\s*="), "Thread spawned per item? Use a bounded pool (ThreadPoolExecutor) fed by a queue.",
         context=_near(R(r"^\s*for\s"), 3)),
    Rule("C8", "P2", PY, R(r"asyncio\.gather\(\s*\*\s*\["), "gather over a list comprehension: unbounded concurrency. Bound it with a Semaphore, TaskGroup + queue workers, or batching."),
    Rule("C8", "P2", JS, R(r"Promise\.all\(\s*\w+\.map\("), "Promise.all over map: unbounded concurrency. Use p-limit/p-queue or batching for large lists."),
    Rule("C8", "P1", frozenset({"cs", "java"}), R(r"new\s+Thread\("), "Raw thread creation: use a bounded pool/Channel or Task-based worker queue.",
         context=_near(R(r"\b(for|foreach|while)\b"), 3)),
    # C4 habitual data structures
    Rule("C4", "P2", PY, R(r"\.pop\(\s*0\s*\)|\.insert\(\s*0\s*,"), "List used as a queue: pop(0)/insert(0, ...) is O(n). Use collections.deque."),
    Rule("C4", "P2", JS, R(r"\.(shift|unshift)\("), "Array used as a queue: shift/unshift is O(n). Use a ring buffer/deque for hot or large queues.",
         context=_near(R(r"\b(while|for)\b"), 3)),
    Rule("C4", "P2", PY, R(r"sorted\([^)]*\)\s*\[\s*(0|-1|:\s*\w+)\s*\]"), "Full sort to take min/max/top-k: use min()/max() or heapq.nsmallest/nlargest (O(n log k))."),
    Rule("C4", "P3", PY, R(r"\bif\s+\w+\s+(not\s+)?in\s+\w*(list|_ids|_items|_seen)\b"), "Membership test on what looks like a list: O(n) per check. Use a set if this runs in a loop."),
    # A10 regex as a grammar
    Rule("A10", "P2", None, R(r"(re\.\w+|new RegExp|Regex)\(.*(\\\(.*\\\)|\[\^\(\)\]|\(\?R\))"), "Regex matching nested parentheses/brackets: if the input nests, write a grammar and parser."),
    # A6 hidden global state
    Rule("A6", "P2", PY, R(r"^\s+global\s+\w+"), "Mutating module-level globals from functions: hidden state, hard to test. Inject state."),
    # E1 injection
    Rule("E1", "P0", None, R(r"(execute|executemany|query|raw|exec_driver_sql)\(\s*f['\"]"), "SQL built with an f-string: use parameterized queries."),
    Rule("E1", "P0", None, R(r"f?['\"`]\s*(SELECT|INSERT|UPDATE|DELETE)\b[^'\"`]*['\"`]\s*(\+|%\s)", I), "SQL built by concatenation: use parameterized queries."),
    Rule("E1", "P0", JS, R(r"`\s*(SELECT|INSERT|UPDATE|DELETE)\b[^`]*\$\{", I), "SQL template literal with interpolation: use parameterized queries."),
    Rule("E1", "P0", PY, R(r"shell\s*=\s*True"), "`shell=True` invites command injection: pass an argument list."),  # keystone: ignore
    Rule("E1", "P1", PY, R(r"\bos\.system\("), "`os.system` runs through the shell: use subprocess with an argument list."),
    Rule("E1", "P0", frozenset({"py", "js", "php", "rb"}), R(r"(?<![\w.])eval\("), "`eval` on dynamic input is code execution."),
    Rule("E1", "P1", JS, R(r"\bexec\(\s*`"), "child_process.exec with a template string: use execFile/spawn with arguments."),
    # E2 hard-coded secrets
    Rule("E2", "P0", None, R(r"(api[_-]?key|secret|token|passwd|password|private[_-]?key)\w*['\"]?\s*[:=]\s*['\"][A-Za-z0-9_\-/+=.]{16,}['\"]", I),
         "Looks like a hard-coded secret: load it from the environment or a secrets manager."),
    # E3 weak hashing
    Rule("E3", "P2", None, R(r"(hashlib\.(md5|sha1)\(|createHash\(\s*['\"](md5|sha1)['\"]|MD5\.Create\(|SHA1\.Create\(|MessageDigest\.getInstance\(\s*\"(MD5|SHA-1)\")"),
         "MD5/SHA-1: acceptable for non-security checksums only. Use SHA-256/BLAKE3, or argon2/bcrypt for passwords."),
    # E4 disabled verification
    Rule("E4", "P0", None, R(r"(verify\s*=\s*False|rejectUnauthorized\s*:\s*false|InsecureSkipVerify\s*:\s*true|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0|ServerCertificateCustomValidationCallback\s*=.*=>\s*true|CERT_NONE)"),  # keystone: ignore
         "TLS verification disabled."),
]

MANIFEST_RULES: list[Rule] = [
    Rule("A3", "P2", None, R(r"python_requires\s*=\s*['\"]>=\s*3\.[0-8]\b|requires-python\s*=\s*['\"]>=\s*3\.[0-8]\b"), "Old Python floor: is this a stated or discovered constraint? If not, target a current version."),
    Rule("A3", "P2", None, R(r"\"target\"\s*:\s*\"(es3|es5|es2015|es2016|es2017)\"", I), "Old JS compile target: confirm it's required."),
    Rule("A3", "P2", None, R(r"-std=(c|gnu)\+\+(98|03|0x|11)\b|CMAKE_CXX_STANDARD\s+(98|11)\b"), "Old C++ standard: confirm it's required."),
    Rule("A3", "P2", None, R(r"<TargetFramework>(net[2-4]\d*|netcoreapp[12]|netstandard1)", I), "Old .NET target: confirm it's required."),
    Rule("A3", "P2", None, R(r"<LangVersion>[1-7](\.\d)?</LangVersion>"), "Old C# language version: confirm it's required."),
    Rule("A3", "P2", None, R(r"^go\s+1\.(1?\d)\s*$"), "Old Go version: confirm it's required."),
]


def is_test_path(p: Path) -> bool:
    s = p.as_posix().lower()
    return "/test" in s or "/tests/" in s or p.name.startswith("test_") or ".test." in p.name or ".spec." in p.name or p.name.endswith("_test.go")


def scan_file(path: Path) -> list[Finding]:
    lang = CODE_EXT.get(path.suffix.lower())
    is_manifest = path.name in MANIFESTS or path.suffix.lower() in MANIFEST_SUFFIX
    if not lang and not is_manifest:
        return []
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return []
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    lines = text.splitlines()
    rules = (CODE_RULES if lang else []) + (MANIFEST_RULES if is_manifest else [])
    test = is_test_path(path)
    out: list[Finding] = []
    for i, line in enumerate(lines):
        if IGNORE_MARK in line:
            continue
        for r in rules:
            if r.langs is not None and lang not in r.langs:
                continue
            if r.skip_tests and test:
                continue
            if r.pattern.search(line) and (r.context is None or r.context(lines, i)):
                out.append(Finding(str(path), i + 1, r.rule, r.severity, r.message, line.strip()[:160]))
                break  # one finding per line keeps output readable
    return out


def iter_files(paths: Iterable[str]) -> Iterable[Path]:
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            yield p
        elif p.is_dir():
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
                for f in files:
                    yield Path(root) / f


def scan(paths: Iterable[str], min_sev: str = "P3") -> list[Finding]:
    limit = SEV_ORDER[min_sev]
    found = [f for p in iter_files(paths) for f in scan_file(p) if SEV_ORDER[f.severity] <= limit]
    return sorted(found, key=lambda f: (SEV_ORDER[f.severity], f.path, f.line))


def format_text(findings: list[Finding]) -> str:
    if not findings:
        return "keystone slop scan: no findings."
    lines = [f"{f.path}:{f.line}  [{f.severity} {f.rule}] {f.message}\n    {f.snippet}" for f in findings]
    counts = {s: sum(1 for f in findings if f.severity == s) for s in SEV_ORDER}
    summary = ", ".join(f"{k}={v}" for k, v in counts.items() if v)
    return "\n".join(lines) + f"\n\n{len(findings)} findings ({summary}). Heuristic: confirm each before acting. Catalog: engineering-taste/references/slop-catalog.md"


def hook_message(event: dict) -> str | None:
    """The findings in the file a PostToolUse event just wrote or edited, as the text fed back to
    the model, or None. Used by --hook and by keystone_hook.py, which runs it in its own process."""
    cwd = Path(event.get("cwd") or os.getcwd())
    cfg = cwd / ".keystone" / "config.json"
    if cfg.is_file():
        try:
            if json.loads(cfg.read_text(encoding="utf-8")).get("scan_on_edit") is False:
                return None
        except (json.JSONDecodeError, OSError):  # keystone: ignore (corrupt config: keep scanning)
            pass
    tool_input = event.get("tool_input") or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not target:
        return None
    path = Path(target)
    if not path.is_absolute():
        path = cwd / path
    findings = [f for f in scan_file(path) if SEV_ORDER[f.severity] <= SEV_ORDER["P2"]]
    if not findings:
        return None
    shown = findings[:10]
    more = f"\n(+{len(findings) - 10} more; run slop_scan.py on the file)" if len(findings) > 10 else ""
    return "keystone slop scan on the file you just edited (heuristic; fix real issues, or mark intended lines with `keystone: ignore`):\n" + "\n".join(
        f"- line {f.line} [{f.severity} {f.rule}] {f.message}" for f in shown
    ) + more


def hook_mode() -> int:
    """PostToolUse hook: scan the file just written/edited, feed findings back to the model."""
    try:
        event = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    msg = hook_message(event)
    if msg:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic engineering-slop scanner (keystone).")
    ap.add_argument("paths", nargs="*", help="files or directories to scan")
    ap.add_argument("--format", choices=["text", "json"], default="text")
    ap.add_argument("--min-severity", choices=list(SEV_ORDER), default="P3", help="report this severity and worse")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any P0/P1 finding (for CI)")
    ap.add_argument("--hook", action="store_true", help="run as a Claude Code PostToolUse hook")
    args = ap.parse_args(argv)
    if args.hook:
        return hook_mode()
    if not args.paths:
        ap.error("give at least one path")
    findings = scan(args.paths, args.min_severity)
    if args.format == "json":
        print(json.dumps([asdict(f) for f in findings], indent=2))
    else:
        print(format_text(findings))
    if args.strict and any(SEV_ORDER[f.severity] <= 1 for f in findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
