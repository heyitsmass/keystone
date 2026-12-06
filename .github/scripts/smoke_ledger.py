#!/usr/bin/env python3
"""Smoke-test ledger_gate.py, the Stop hook that holds the turn open while .keystone/ledger.md
has open rows. Runs the script as Claude Code would (event JSON on stdin) against temp projects.
Stdlib only."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "plugins" / "keystone" / "scripts" / "ledger_gate.py"

HEAD = "# Completion ledger\nRequest: track my books\n\n| # | Requirement | Status | Evidence / needs |\n|---|---|---|---|\n"
CLOSED_ROWS = (
    "| 1 | Import Bookly CSV | done | ran import: 9 added |\n"
    "| 3 | Notion sync | **Blocked** | needs: NOTION_TOKEN from user (asked); built against a local mock |\n"
    "| 4 | Dark mode | `out of scope` | user said skip it |\n"
)
OPEN_ROW = "| 2 | Year export | open | |\n"
NO_NEEDS_ROW = "| 5 | Email digest | blocked | waiting on SMTP |\n"


class CheckFailed(Exception):
    pass


SESSION_TRANSCRIPT: Path | None = None  # the default session, started before any test ledger is written


def new_transcript(path: Path, started: float) -> Path:
    """A Claude Code transcript whose session began at `started` (its first entry's timestamp;
    the gate prefers the file's creation time where the OS records one)."""
    stamp = datetime.fromtimestamp(started, timezone.utc).isoformat().replace("+00:00", "Z")
    path.write_text(json.dumps({"type": "user", "timestamp": stamp}) + "\n", encoding="utf-8")
    return path


def touch(path: Path, offset: float) -> None:
    when = time.time() + offset
    os.utime(path, (when, when))


def gate(stdin: str | bytes) -> subprocess.CompletedProcess[bytes]:
    data = stdin.encode("utf-8") if isinstance(stdin, str) else stdin
    return subprocess.run([sys.executable, str(GATE)], input=data, capture_output=True, timeout=60, check=False)


def stop(cwd: Path, session: str = "smoke", active: bool = False, transcript: Path | str | None = None,
         **extra: object) -> dict | None:
    """Send one Stop event; return the parsed JSON output, or None when the gate stayed silent."""
    event = {
        "session_id": session, "transcript_path": str(SESSION_TRANSCRIPT if transcript is None else transcript),
        "cwd": str(cwd), "hook_event_name": "Stop", "stop_hook_active": active, **extra,
    }
    proc = gate(json.dumps(event))
    expect(proc.returncode == 0 and not proc.stderr, "gate exited non-zero or wrote to stderr", proc)
    out = proc.stdout.decode("utf-8").strip()
    if not out:
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError as e:
        raise CheckFailed(f"gate printed invalid JSON: {out!r}") from e


def expect(cond: bool, msg: str, proc: subprocess.CompletedProcess[bytes] | None = None) -> None:
    if not cond:
        if proc is not None:
            msg += f"\n  exit={proc.returncode}\n  stdout={proc.stdout!r}\n  stderr={proc.stderr!r}"
        raise CheckFailed(msg)


def project(tmp: Path, name: str, ledger: str | None) -> Path:
    root = tmp / name
    (root / ".git").mkdir(parents=True)  # the gate walks up to the git root
    if ledger is not None:
        (root / ".keystone").mkdir()
        (root / ".keystone" / "ledger.md").write_text(ledger, encoding="utf-8")
    return root


def is_block(out: dict | None) -> bool:
    return bool(out) and out.get("decision") == "block" and isinstance(out.get("reason"), str)


def check(tmp: Path) -> list[str]:
    global SESSION_TRANSCRIPT
    SESSION_TRANSCRIPT = new_transcript(tmp / "session.jsonl", time.time() - 5)
    done: list[str] = []

    p = project(tmp, "no-ledger", None)
    expect(stop(p) is None, "no ledger: expected silent allow")
    done.append("no ledger")

    p = project(tmp, "closed", HEAD + CLOSED_ROWS)
    expect(stop(p) is None, "all rows done/blocked-with-needs/out-of-scope: expected allow")
    done.append("all closed")

    p = project(tmp, "open", HEAD + CLOSED_ROWS + OPEN_ROW)
    (p / "src" / "deep").mkdir(parents=True)
    out = stop(p / "src" / "deep")  # from a subdirectory: finds the ledger at the git root
    expect(is_block(out), f"open row: expected a block, got {out!r}")
    reason = out["reason"]
    expect("#2 Year export (open)" in reason and "1 open row" in reason, f"open row not listed: {reason!r}")
    expect("#1" not in reason and "#3" not in reason, f"closed rows listed as open: {reason!r}")
    expect((p / ".keystone" / "ledger-gate.json").is_file(), "no loop-guard state written")
    ignore = p / ".keystone" / ".gitignore"
    expect(ignore.is_file() and ignore.read_text(encoding="utf-8") == "ledger-gate.json\n", "state file not git-ignored")
    done.append("open row blocks (from a subdir)")

    p = project(tmp, "stale", HEAD + OPEN_ROW)
    ledger = p / ".keystone" / "ledger.md"
    touch(ledger, -3600)  # written by an earlier session
    later = new_transcript(tmp / "later.jsonl", time.time() - 1)
    expect(stop(p, session="later", transcript=later) is None, "ledger older than the session: expected allow")
    ledger.write_text(HEAD + OPEN_ROW + "| 6 | Search | open | |\n", encoding="utf-8")
    touch(ledger, 2)  # this session updated it
    out = stop(p, session="later", transcript=later)
    expect(is_block(out) and "2 open rows" in out["reason"], f"ledger touched during the session: expected a block, got {out!r}")
    p = project(tmp, "opencode-start", HEAD + OPEN_ROW)
    expect(stop(p, transcript="", keystone_session_start=time.time() + 60) is None, "keystone_session_start after the ledger: expected allow")
    expect(is_block(stop(p, transcript="", keystone_session_start=time.time() - 60)), "keystone_session_start before the ledger: expected a block")
    p = project(tmp, "unknown-start", HEAD + OPEN_ROW)
    expect(stop(p, session="blind", transcript="") is None, "unknown session start: the first stop should be allowed")
    state = json.loads((p / ".keystone" / "ledger-gate.json").read_text(encoding="utf-8"))
    expect(state.get("session_id") == "blind" and isinstance(state.get("first_seen"), float), f"first_seen not recorded: {state!r}")
    expect(stop(p, session="blind", transcript="") is None, "unknown start: a ledger older than first_seen should be allowed")
    touch(p / ".keystone" / "ledger.md", 2)
    expect(is_block(stop(p, session="blind", transcript="")), "unknown start: a ledger touched after first_seen should block")
    done.append("ledger from before the session allowed, touched during it blocks (transcript, OpenCode start, first-seen)")

    for name, existing, expected in (
        ("ignore-append", "notes.md", "notes.md\nledger-gate.json\n"),
        ("ignore-kept", "# mine\n/ledger-gate.json\n", "# mine\n/ledger-gate.json\n"),
    ):
        p = project(tmp, name, HEAD + OPEN_ROW)
        (p / ".keystone" / ".gitignore").write_bytes(existing.encode("utf-8"))
        expect(is_block(stop(p)), f"{name}: expected a block")
        got = (p / ".keystone" / ".gitignore").read_bytes().decode("utf-8")
        expect(got == expected, f"{name}: .keystone/.gitignore should be {expected!r}, got {got!r}")
    done.append(".keystone/.gitignore created or appended, never rewritten")

    p = project(tmp, "no-needs", HEAD + CLOSED_ROWS + NO_NEEDS_ROW)
    out = stop(p)
    expect(is_block(out) and "#5 Email digest" in out["reason"], f"blocked without needs: expected a block, got {out!r}")
    done.append("blocked without needs: blocks")

    p = project(tmp, "odd", HEAD + "| 6 | Search | finished | |\n| 7 | Tags | in progress | |\n")
    out = stop(p)
    expect(is_block(out) and "#6 Search" in out["reason"] and "#7 Tags" in out["reason"], f"unrecognized/in-progress: {out!r}")
    done.append("unrecognized and in-progress statuses block")

    many = HEAD + "".join(f"| {i} | Feature {i} | open | |\n" for i in range(1, 16))
    out = stop(project(tmp, "many", many))
    expect(is_block(out) and "#10 Feature 10" in out["reason"] and "#11 " not in out["reason"] and "5 more" in out["reason"],
           f"expected 10 rows listed and '5 more': {out!r}")
    done.append("lists at most 10 rows")

    p = project(tmp, "opt-out", HEAD + OPEN_ROW)
    (p / ".keystone" / "config.json").write_text('{"ledger_gate": false}', encoding="utf-8")
    expect(stop(p) is None, "config ledger_gate=false: expected allow")
    done.append("config opt-out")

    p = project(tmp, "plan", HEAD + OPEN_ROW)
    expect(stop(p, permission_mode="plan") is None, "plan mode: expected allow (the agent may not build)")
    expect(is_block(stop(p, permission_mode="acceptEdits")), "acceptEdits mode: expected a block")
    done.append("plan mode allowed")

    p = project(tmp, "bg", HEAD + OPEN_ROW)
    expect(stop(p, background_tasks=[{"id": "a", "type": "subagent", "status": "running"}]) is None,
           "running background subagent: expected allow")
    expect(is_block(stop(p, background_tasks=[{"id": "b", "type": "shell", "status": "running", "command": "npm run dev"}])),
           "a background shell (dev server) must not disable the gate")
    done.append("waits for background subagents, not shells")

    p = project(tmp, "loop", HEAD + OPEN_ROW)
    outs = [stop(p, active=i > 0) for i in range(4)]
    expect(all(is_block(o) for o in outs[:3]), f"first 3 unchanged stops should block: {outs[:3]!r}")
    expect(outs[3] is not None and "decision" not in outs[3] and "gave up" in outs[3].get("systemMessage", ""),
           f"4th unchanged stop should be allowed with a systemMessage: {outs[3]!r}")
    expect(is_block(stop(p, active=False)), "the next user turn should get a fresh run of blocks")
    for i in range(2):
        stop(p, active=True)
    (p / ".keystone" / "ledger.md").write_text(HEAD + OPEN_ROW.replace("| |", "| started: export.py |"), encoding="utf-8")
    expect(is_block(stop(p, active=True)), "a changed ledger should reset the no-progress counter")
    expect(is_block(stop(p, session="other", active=True)), "a new session should not inherit the counter")
    done.append("gives up after 3 unchanged blocks, resets on change")

    tables = (
        "# Completion ledger\n\n| Area | Notes |\n|---|---|\n| UI | open questions |\n\n"
        "```\n| # | Requirement | Status | Evidence |\n| 9 | example | open | |\n```\n\n"
        + HEAD.split("\n", 2)[2] + CLOSED_ROWS + "\nPhase 2:\n\n"
        "| ID | Requirement | **Status** | Evidence / needs |\n| :-- | --- | :-: | --- |\n| 8 | Shelf view | open | |\n"
    )
    out = stop(project(tmp, "tables", tables))
    expect(is_block(out) and "#8 Shelf view" in out["reason"] and "#9" not in out["reason"] and "1 open row" in out["reason"],
           f"multiple tables / fenced example / non-status table: {out!r}")
    done.append("multiple tables, fenced examples ignored")

    p = project(tmp, "bom", None)
    (p / ".keystone").mkdir()
    (p / ".keystone" / "ledger.md").write_text(HEAD.split("\n", 3)[3] + OPEN_ROW, encoding="utf-8-sig")  # table on line 1
    expect(is_block(stop(p)), "ledger saved with a UTF-8 BOM: header not recognized")

    for name, text in (("prose","# Completion ledger\nnothing tabular | here\n"), ("binary", "\x00\xff| broken")):
        expect(stop(project(tmp, f"malformed-{name}", text)) is None, f"malformed ledger ({name}): expected allow")
    p = project(tmp, "bad-config", HEAD + OPEN_ROW)
    (p / ".keystone" / "config.json").write_text("{not json", encoding="utf-8")
    (p / ".keystone" / "ledger-gate.json").write_text("[1, 2", encoding="utf-8")
    expect(is_block(stop(p)), "corrupt config/state: gate should still work")
    for garbage in (b"", b"not json", b"[1, 2]", b'{"cwd": 42}', b"\xff\xfe\x00", b'{"cwd": "\\u0000"}'):
        proc = gate(garbage)
        expect(proc.returncode == 0 and not proc.stdout.strip() and not proc.stderr, f"garbage stdin {garbage!r}: expected silent allow", proc)
    done.append("malformed ledger, corrupt config/state and garbage stdin never crash")

    proc = subprocess.run(
        [sys.executable, str(GATE), "--check", str(project(tmp, "check", HEAD + CLOSED_ROWS + OPEN_ROW))],
        capture_output=True, timeout=60, check=False,
    )
    report = json.loads(proc.stdout)
    expect(proc.returncode == 0 and report["rows"] == 4 and [r["id"] for r in report["open"]] == ["2"], "--check report wrong", proc)
    done.append("--check")
    return done


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        try:
            done = check(Path(tmp))
        except CheckFailed as e:
            print(f"smoke_ledger: FAIL: {e}", file=sys.stderr)
            return 1
    print(f"smoke_ledger: OK ({'; '.join(done)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
