#!/usr/bin/env python3
"""keystone ledger gate: refuse to end the turn while the completion ledger has open rows.

Usage:
  ledger_gate.py              # Claude Code Stop hook mode (reads the hook event JSON on stdin)
  ledger_gate.py --check DIR  # print what the gate sees for DIR's project as JSON; changes nothing

The ledger is <project>/.keystone/ledger.md, written by the agent as the continuance skill
describes: markdown tables with a Status column. A row is closed when its status is `done`,
`out-of-scope`, or `blocked` with "needs:" in the evidence column; `open`, `in-progress`,
anything unrecognized, and `blocked` without "needs:" keep it open.

Hook mode blocks the stop with {"decision": "block", "reason": ...} while any row is open. It
does nothing when there is no ledger, when the ledger was last written before the current
session started (left over from an earlier request), when .keystone/config.json has
{"ledger_gate": false}, in plan mode (the agent may not build), or while background subagents
are running (the agent is waiting on them, not giving up). Loop guard: after 3 consecutive
blocks in one session with the ledger unchanged, it lets the stop through and tells the user
why. State lives in .keystone/ledger-gate.json, which it lists in .keystone/.gitignore. Any
error allows the stop: the gate must never trap a session.

Session start, in order: `keystone_session_start` (epoch seconds; the OpenCode plugin,
opencode/v1/ or v2/keystone-ledger-gate.js, sends the session's created time with its Stop-shaped event),
the creation time of transcript_path, the first timestamp inside it (Linux has no file
creation time), then the time this gate first saw the session. Unknown: no gating.
Stdlib only, Python 3.10+.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

LEDGER_REL = Path(".keystone") / "ledger.md"
CONFIG_NAME = "config.json"
STATE_NAME = "ledger-gate.json"
MAX_UNCHANGED_BLOCKS = 3
MAX_LISTED = 10
MAX_LEDGER_BYTES = 2_000_000
MAX_REQ_CHARS = 80
TRANSCRIPT_LINES = 20  # how far into the transcript to look for its first timestamp

DELEGATED_TASK_TYPES = {"workflow", "cloud session"}  # plus any type naming an agent ("subagent", ...)
CLOSED = {"done", "out-of-scope"}
OPEN = {"open", "in-progress"}
ID_HEADERS = {"#", "id", "no", "no.", "num", "number"}
REQ_HEADERS = ("requirement", "item", "task", "feature")
NEEDS_RE = re.compile(r"\bneeds\s*:", re.IGNORECASE)
SEPARATOR_RE = re.compile(r":?-+:?")
CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")
FENCE_RE = re.compile(r"^(```|~~~)")

GUIDANCE = (
    "The user asked for the whole request; keep building. If the remaining work is large, split it "
    "into briefs and hand them to subagents, then review and update the ledger. A row may only be "
    "closed as done (with evidence), blocked (with 'needs:' something only the user can supply, "
    "everything around it built), or out-of-scope (where the user said so)."
)


@dataclass
class Row:
    id: str
    requirement: str
    status: str
    why: str | None  # None when the row is closed; otherwise why it counts as open


@dataclass
class Columns:
    status: int
    id: int | None
    requirement: int | None


def norm(cell: str) -> str:
    """Status/header cell as a bare lowercase word: drop markdown emphasis and code ticks."""
    return re.sub(r"[\s_]+", "-", cell.strip().strip("*`_~ ").strip()).lower()


def plain(cell: str) -> str:
    return cell.strip().strip("*`_~ ").strip()


def split_row(line: str) -> list[str]:
    s = line.strip()[1:]  # drop the leading pipe
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in CELL_SPLIT_RE.split(s)]


def is_separator(cells: list[str]) -> bool:
    filled = [c.replace(" ", "") for c in cells if c.strip()]
    return bool(filled) and all(SEPARATOR_RE.fullmatch(c) for c in filled)


def header_columns(normed: list[str]) -> Columns:
    status = normed.index("status")
    ident = next((i for i, c in enumerate(normed) if c in ID_HEADERS), None)
    req = next((i for i, c in enumerate(normed) if c.startswith(REQ_HEADERS)), None)
    if req is None:
        req = next((i for i in range(len(normed)) if i not in (status, ident)), None)
    return Columns(status=status, id=ident, requirement=req)


def make_row(cells: list[str], cols: Columns, ordinal: int) -> Row:
    def cell(i: int | None) -> str:
        return cells[i] if i is not None and i < len(cells) else ""

    raw = plain(cell(cols.status))
    status = norm(raw)
    if status in CLOSED:
        why = None
    elif status == "blocked":
        # "needs:" belongs in the last column; any cell after Status tolerates a stray pipe in the text.
        why = None if any(NEEDS_RE.search(c) for c in cells[cols.status + 1:]) else "blocked without 'needs:'"
    elif status in OPEN:
        why = status
    else:
        why = f"status {raw!r} is not open/in-progress/done/blocked/out-of-scope" if raw else "no status"
    requirement = plain(cell(cols.requirement))
    if len(requirement) > MAX_REQ_CHARS:
        requirement = requirement[: MAX_REQ_CHARS - 3].rstrip() + "..."
    return Row(id=plain(cell(cols.id)) or str(ordinal), requirement=requirement, status=raw, why=why)


def parse_ledger(text: str) -> list[Row]:
    """Every data row of every table that has a Status column. Tables without one, rows before a
    header, separator rows, empty rows and fenced code blocks are ignored."""
    rows: list[Row] = []
    cols: Columns | None = None
    in_fence = False
    for line in text.splitlines():
        s = line.strip()
        if FENCE_RE.match(s):
            in_fence = not in_fence
            cols = None
            continue
        if in_fence or not s.startswith("|"):
            cols = None  # a table ends at the first non-table line
            continue
        cells = split_row(s)
        if is_separator(cells):
            continue
        normed = [norm(c) for c in cells]
        if "status" in normed:
            cols = header_columns(normed)
            continue
        if cols is None or not any(cells):
            continue
        rows.append(make_row(cells, cols, len(rows) + 1))
    return rows


def search_dirs(cwd: Path) -> list[Path]:
    """cwd and its parents up to the git root; just cwd outside a git repo."""
    chain = [cwd, *cwd.parents]
    for i, d in enumerate(chain):
        if (d / ".git").exists():
            return chain[: i + 1]
    return [cwd]


def find_ledger(cwd: Path) -> Path | None:
    for d in search_dirs(cwd):
        p = d / LEDGER_REL
        if p.is_file():
            return p
    return None


def gate_enabled(keystone_dir: Path) -> bool:
    cfg = keystone_dir / CONFIG_NAME
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True  # no config, or a corrupt one: keep the default
    return not (isinstance(data, dict) and data.get("ledger_gate") is False)


def read_ledger(path: Path) -> bytes:
    with path.open("rb") as f:
        return f.read(MAX_LEDGER_BYTES)


def display_path(ledger: Path, cwd: Path) -> str:
    try:
        return os.path.relpath(ledger, cwd).replace(os.sep, "/")
    except ValueError:  # different drive on Windows
        return ledger.as_posix()


def block_reason(open_rows: list[Row], shown_path: str) -> str:
    listed = "; ".join(
        f"#{r.id} {r.requirement or '(no requirement text)'} ({r.why})" for r in open_rows[:MAX_LISTED]
    )
    more = f"; and {len(open_rows) - MAX_LISTED} more" if len(open_rows) > MAX_LISTED else ""
    noun = "row" if len(open_rows) == 1 else "rows"
    return f"Keystone ledger gate: {shown_path} still has {len(open_rows)} open {noun}: {listed}{more}. {GUIDANCE}"


def load_state(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_state(keystone_dir: Path, state: dict) -> None:
    try:
        (keystone_dir / STATE_NAME).write_text(json.dumps(state) + "\n", encoding="utf-8")
        ignore_state_file(keystone_dir)
    except OSError:
        pass  # read-only project: the gate still works, only the loop guard loses its memory


def ignore_state_file(keystone_dir: Path, name: str = STATE_NAME) -> None:
    """Keep keystone's bookkeeping (this gate's and keystone_hook.py's) out of git; ledger.md and
    config.json stay committable. Creates .keystone/.gitignore if missing, otherwise only appends
    the line when it's absent."""
    path = keystone_dir / ".gitignore"
    if not path.exists():
        path.write_text(name + "\n", encoding="utf-8", newline="\n")
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    if any(line.strip() in (name, "/" + name) for line in text.splitlines()):
        return
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(("\n" if text and not text.endswith("\n") else "") + name + "\n")


def file_birth_time(path: Path) -> float | None:
    try:
        st = path.stat()
    except OSError:  # keystone: ignore (no transcript file: start unknown, caller falls back)
        return None
    born = getattr(st, "st_birthtime", None)  # Windows (3.12+), macOS, BSD
    if born is None and os.name == "nt":
        born = st.st_ctime  # creation time on Windows before Python 3.12
    return float(born) if born else None


def first_timestamp(transcript: Path) -> float | None:
    """The first `timestamp` among the transcript's opening entries, as epoch seconds."""
    try:
        with transcript.open(encoding="utf-8", errors="replace") as f:
            for _, line in zip(range(TRANSCRIPT_LINES), f):
                try:
                    stamp = json.loads(line).get("timestamp")
                    if isinstance(stamp, str):
                        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
                except (ValueError, AttributeError):
                    continue  # not JSON, not an object, or not an ISO time: try the next entry
    except OSError:  # keystone: ignore (unreadable transcript: start unknown, caller falls back)
        return None
    return None


def session_start(event: dict) -> float | None:
    """When the session began, as epoch seconds, or None when the event doesn't say."""
    explicit = event.get("keystone_session_start")
    if isinstance(explicit, (int, float)) and not isinstance(explicit, bool) and explicit > 0:
        return float(explicit)
    transcript = event.get("transcript_path")
    if not isinstance(transcript, str) or not transcript:
        return None
    path = Path(transcript)
    return file_birth_time(path) or first_timestamp(path)


def delegated_work_in_flight(tasks: object) -> bool:
    """True when a background subagent, workflow or cloud session is still running. Background
    shells and monitors don't count: a dev server or a log tail can run for the whole session."""
    if not isinstance(tasks, list):
        return False
    for task in tasks:
        kind = str(task.get("type", "")).lower() if isinstance(task, dict) else ""
        if "agent" in kind or kind in DELEGATED_TASK_TYPES:
            return True
    return False


def decide(event: dict) -> dict | None:
    """The hook's JSON output for one Stop event, or None to allow the stop silently."""
    cwd = Path(event.get("cwd") or os.getcwd()).resolve()
    ledger = find_ledger(cwd)
    if ledger is None or not gate_enabled(ledger.parent) or event.get("permission_mode") == "plan":
        return None
    if delegated_work_in_flight(event.get("background_tasks")):
        return None  # waiting on subagents; the agent is re-invoked when their results land
    raw = read_ledger(ledger)
    open_rows = [r for r in parse_ledger(raw.decode("utf-8", errors="replace").lstrip("\ufeff")) if r.why]
    if not open_rows:
        return None

    keystone_dir = ledger.parent
    state = load_state(keystone_dir / STATE_NAME)
    session_id = str(event.get("session_id") or "")
    same_session = state.get("session_id") == session_id
    first_seen = state.get("first_seen") if same_session else None
    if not isinstance(first_seen, (int, float)):
        first_seen = None
    started = session_start(event) or first_seen
    if started is None:
        # No way to tell this ledger from one left over by an earlier session yet: remember
        # when this session was first seen and judge the ledger against that from now on.
        save_state(keystone_dir, {"session_id": session_id, "ledger_hash": "", "consecutive_blocks": 0, "first_seen": time.time()})
        return None
    if ledger.stat().st_mtime < started:
        return None  # last written before this session began: left over from an earlier request

    digest = hashlib.sha256(raw).hexdigest()
    blocks = state.get("consecutive_blocks") if same_session and state.get("ledger_hash") == digest else 0
    if not isinstance(blocks, int) or event.get("stop_hook_active") is False:
        blocks = 0  # a stop the gate didn't cause starts a new run of blocks
    shown = display_path(ledger, cwd)
    record = {"session_id": session_id, "ledger_hash": digest, "first_seen": first_seen or time.time()}
    if blocks >= MAX_UNCHANGED_BLOCKS:
        save_state(keystone_dir, {**record, "consecutive_blocks": 0})
        return {
            "systemMessage": (
                f"Keystone ledger gate gave up: {shown} still has {len(open_rows)} open "
                f"{'row' if len(open_rows) == 1 else 'rows'}, but it did not change across "
                f"{MAX_UNCHANGED_BLOCKS} blocked stops, so the turn was allowed to end."
            )
        }
    save_state(keystone_dir, {**record, "consecutive_blocks": blocks + 1})
    return {"decision": "block", "reason": block_reason(open_rows, shown)}


def hook_mode() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))  # keystone: ignore (one small hook event)
        out = decide(event) if isinstance(event, dict) else None
    except Exception:  # keystone: ignore (never trap a session: any failure allows the stop)
        return 0
    if out:
        print(json.dumps(out))
    return 0


def check_mode(directory: str) -> int:
    cwd = Path(directory).resolve()
    ledger = find_ledger(cwd)
    report: dict = {"ledger": ledger.as_posix() if ledger else None, "enabled": True, "rows": 0, "open": [], "reason": None}
    if ledger is not None:
        report["enabled"] = gate_enabled(ledger.parent)
        rows = parse_ledger(read_ledger(ledger).decode("utf-8", errors="replace").lstrip("\ufeff"))
        open_rows = [r for r in rows if r.why]
        report["rows"] = len(rows)
        report["open"] = [asdict(r) for r in open_rows]
        if open_rows:
            report["reason"] = block_reason(open_rows, display_path(ledger, cwd))
    print(json.dumps(report, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Stop gate for the keystone completion ledger.")
    ap.add_argument("--check", metavar="DIR", help="report the ledger the gate would read for DIR, as JSON")
    args = ap.parse_args(argv)
    if args.check is not None:
        return check_mode(args.check)
    return hook_mode()


if __name__ == "__main__":
    sys.exit(main())
