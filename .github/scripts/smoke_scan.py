#!/usr/bin/env python3
"""Smoke-test slop_scan.py: CLI mode flags an obvious tell, and --hook mode
emits valid PostToolUse JSON. Stdlib only."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCANNER = ROOT / "plugins" / "keystone" / "scripts" / "slop_scan.py"
# Bare `except:` is rule B1 (P1) with no context predicate, so it always fires.
SAMPLE = "def f():\n    try:\n        return 1 / 0\n    except:\n        return 0\n"


def run(args: list[str], stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCANNER), *args],
        input=stdin, capture_output=True, text=True, timeout=60, check=False,
    )


def fail(msg: str, proc: subprocess.CompletedProcess[str] | None = None) -> int:
    print(f"smoke_scan: FAIL: {msg}", file=sys.stderr)
    if proc is not None:
        print(f"  exit={proc.returncode}\n  stdout={proc.stdout!r}\n  stderr={proc.stderr!r}", file=sys.stderr)
    return 1


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        sample = Path(tmp) / "sample.py"
        sample.write_text(SAMPLE, encoding="utf-8")

        # 1. CLI JSON output reports the bare except on line 4.
        proc = run([str(sample), "--format", "json"])
        if proc.returncode != 0:
            return fail("scanner exited non-zero in report mode", proc)
        try:
            findings = json.loads(proc.stdout)
        except json.JSONDecodeError:
            return fail("--format json did not print valid JSON", proc)
        if not any(f["rule"] == "B1" and f["line"] == 4 for f in findings):
            return fail("expected a B1 finding on line 4", proc)

        # 2. --strict exits 1 on a P1 finding.
        proc = run([str(sample), "--strict"])
        if proc.returncode != 1:
            return fail("--strict should exit 1 on a P1 finding", proc)

        # 3. --hook with a realistic PostToolUse event prints valid hook JSON.
        event = {
            "session_id": "smoke-test",
            "transcript_path": str(Path(tmp) / "transcript.jsonl"),
            "cwd": tmp,
            "hook_event_name": "PostToolUse",
            "tool_name": "Write",
            "tool_input": {"file_path": str(sample), "content": SAMPLE},
            "tool_response": {"filePath": str(sample), "success": True},
        }
        proc = run(["--hook"], stdin=json.dumps(event))
        if proc.returncode != 0:
            return fail("--hook exited non-zero", proc)
        try:
            out = json.loads(proc.stdout)
        except json.JSONDecodeError:
            return fail("--hook did not print valid JSON", proc)
        hso = out.get("hookSpecificOutput", {})
        if hso.get("hookEventName") != "PostToolUse" or "B1" not in hso.get("additionalContext", ""):
            return fail("--hook output missing PostToolUse event name or the B1 finding", proc)

        # 4. --hook on a clean file stays silent.
        clean = Path(tmp) / "clean.py"
        clean.write_text("def g():\n    return 1\n", encoding="utf-8")
        event["tool_input"] = {"file_path": str(clean), "content": ""}
        proc = run(["--hook"], stdin=json.dumps(event))
        if proc.returncode != 0 or proc.stdout.strip():
            return fail("--hook should print nothing for a clean file", proc)

    print("smoke_scan: OK (report, --strict, --hook findings, --hook clean)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
