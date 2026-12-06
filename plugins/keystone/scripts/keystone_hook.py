#!/usr/bin/env python3
"""keystone session guards: one hook script for SessionStart, PostToolUse and PostToolUseFailure.

Usage:
  keystone_hook.py                # Claude Code hook mode (reads the hook event JSON on stdin)
  keystone_hook.py --guards-only  # the same without the slop scan (OpenCode, where the slop-scan
                                  # plugin scans edits itself)

One script for every event, so a tool call costs one Python start instead of one per feature:

- SessionStart, ledger reminder: after compaction or resume, when .keystone/ledger.md has open
  rows (the ledger gate's rule, ledger_gate.parse_ledger), adds the request line, up to 15 open
  rows and a note to keep building to the agent's context. On startup only when the ledger was
  written in the last `ledger_reminder_hours`. Unlike the Stop gate, the ledger doesn't have to
  be written during this session: a compacted or resumed session is the same work continuing.
- PostToolUse on Write/Edit/MultiEdit: slop_scan.py's hook (same findings, same opt-out).
- Loop guard, Bash: the same whitespace-collapsed command failing with the same error
  signature (the last 2 KB of its output with digits, hex, times and paths normalized) 3 times,
  or the same failure right after edits to the same file 3 times (the patch-retry loop), gets
  one note per signature to stop retrying and find the root cause. A success of the command
  resets its count. Failures arrive as PostToolUseFailure (`error`); a PostToolUse whose
  tool_response is a string or carries a non-zero exit code counts too.
- Context reminder, every PostToolUse/PostToolUseFailure: when the newest main-chain assistant
  message in transcript_path (only the file's tail is read) used at least
  `context_reminder_pct` of the context window, one note per session not to rush because of
  it. Compaction re-arms it (SessionStart "compact", or the usage falling below half the
  threshold). Window: "context_limit" in the config, else $KEYSTONE_CONTEXT_LIMIT, else the
  limit the event carries (OpenCode sends keystone_context), else from the model id: "[1m]",
  Fable, Mythos, Opus/Sonnet 4.6+ and Haiku 5+ have 1M, anything else 200K, and more than 200K
  in use means 1M.

Opt-outs and settings in .keystone/config.json: ledger_reminder (true), ledger_reminder_hours
(24), context_reminder (true), context_reminder_pct (70), context_limit (from the model),
loop_guard (true); scan_on_edit is slop_scan's.

State (per session, bounded): .keystone/hook-state.json, listed in .keystone/.gitignore, when the
project already has a .keystone/ folder. The guards never create one: otherwise the state goes to
a per-user cache, hook-state-<hash of the project root>.json in $KEYSTONE_CACHE_DIR, else
%LOCALAPPDATA%\\keystone (Windows), ~/Library/Caches/keystone (macOS), $XDG_CACHE_HOME/keystone or
~/.cache/keystone; cache files untouched for 14 days are pruned when one is written. Any error:
exit 0 with no output. Stdlib only, Python 3.10+.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

KEYSTONE = ".keystone"
CONFIG_NAME = "config.json"
STATE_NAME = "hook-state.json"
SCAN_TOOLS = {"Write", "Edit", "MultiEdit"}  # what slop_scan's hook scans
EDIT_TOOLS = SCAN_TOOLS | {"NotebookEdit"}
SHELL_TOOLS = {"Bash"}
CONTINUING = {"compact": "compacted", "resume": "resumed", "fork": "resumed"}

REPEATS = 3
MAX_SESSIONS = 20
MAX_FAILURES = 50
MAX_WARNED = 50
MAX_EDITS = 10
MAX_ROWS = 15
MAX_REQUEST_CHARS = 300
MAX_CMD_SHOWN = 120
ERROR_TAIL_CHARS = 2048
TAIL_BYTES = (256 * 1024, 1024 * 1024)  # read this much of the transcript's end; the second only if the first holds no usage
DEFAULT_WINDOW = 200_000
LARGE_WINDOW = 1_000_000
DEFAULT_PCT = 70
DEFAULT_REMINDER_HOURS = 24
CACHE_PREFIX = "hook-state-"
CACHE_MAX_AGE_S = 14 * 24 * 3600

MODEL_RE = re.compile(r"claude-(opus|sonnet|haiku)-(\d{1,2})(?:-(\d{1,2}))?(?!\d)")
REQUEST_RE = re.compile(r"^\s*[*_]*request[*_]*\s*:\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)
TIME_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?|\b\d{1,2}:\d{2}:\d{2}(?:[.,]\d+)?\b"
)
PATH_RE = re.compile(r"[A-Za-z]:[\\/][^\s\"'<>|]*|(?<![\w.~])(?:~|\.{1,2})?/[^\s\"'<>|:]+")
HEX_RE = re.compile(r"\b0x[0-9a-f]+\b|\b(?=[0-9a-f-]*\d)[0-9a-f]{8,}(?:-[0-9a-f]{4,})*\b", re.IGNORECASE)
DIGITS_RE = re.compile(r"\d+")
SPACE_RE = re.compile(r"\s+")

LOOP_ADVICE = (
    "Stop retrying variations; find the root cause. If the fix needs a design change, run a "
    "course-correction checkpoint (or keep building the parts that don't depend on it)."
)


# ---- project, config, state ----------------------------------------------------------------

def project_dirs(cwd: Path) -> list[Path]:
    """cwd and its parents up to the git root; just cwd outside a git repo (ledger_gate.search_dirs'
    rule, repeated here so the per-tool-call path doesn't pay for importing the gate)."""
    chain = [cwd, *cwd.parents]
    for i, d in enumerate(chain):
        if (d / ".git").exists():
            return chain[: i + 1]
    return [cwd]


def keystone_dir(cwd: Path) -> tuple[Path | None, Path]:
    """(the nearest existing .keystone/ up to the git root or None, the project root)."""
    dirs = project_dirs(cwd)
    return next((d / KEYSTONE for d in dirs if (d / KEYSTONE).is_dir()), None), dirs[-1]


def cache_dir() -> Path:
    """The per-user cache folder for projects without a .keystone/ of their own."""
    override = os.environ.get("KEYSTONE_CACHE_DIR", "")
    if override:
        return Path(override)
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "keystone"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "keystone"
    xdg = os.environ.get("XDG_CACHE_HOME", "")
    return (Path(xdg) if xdg and Path(xdg).is_absolute() else Path.home() / ".cache") / "keystone"


def state_file(kdir: Path | None, root: Path) -> Path:
    """Where a project's guard state lives (args: keystone_dir's pair): in its .keystone/ when it
    has one, else in the per-user cache, keyed by the project root, so no project grows a folder."""
    if kdir is not None:
        return kdir / STATE_NAME
    return cache_dir() / f"{CACHE_PREFIX}{digest(os.path.normcase(str(root)))}.json"


def prune_cache(folder: Path, keep: Path) -> None:
    """Drop cache files no session has written for CACHE_MAX_AGE_S (projects gone quiet)."""
    cutoff = time.time() - CACHE_MAX_AGE_S
    for old in folder.glob(f"{CACHE_PREFIX}*.json"):
        try:
            if old != keep and old.stat().st_mtime < cutoff:
                old.unlink()
        except OSError:  # keystone: ignore (another hook got there first, or it's locked: next time)
            continue


def load_config(kdir: Path) -> dict:
    try:
        data = json.loads((kdir / CONFIG_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}  # no config, or a corrupt one: defaults
    return data if isinstance(data, dict) else {}


def enabled(cfg: dict, key: str) -> bool:
    return cfg.get(key) is not False


def number(value: object, lo: float, hi: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not lo <= value <= hi:
        return None
    return float(value)


def digest(*parts: str) -> str:
    return hashlib.blake2b("\0".join(parts).encode("utf-8", errors="replace"), digest_size=8).hexdigest()


class State:
    """The guard state file (see state_file): {"sessions": {key: {...}}}. Read at most once, written
    only when something changed, atomically, pruned to the newest sessions and entries."""

    def __init__(self, path: Path, in_project: bool, key: str):
        self.path, self.in_project, self.key = path, in_project, key
        self.data: dict | None = None
        self.dirty = False

    def _load(self) -> dict:
        if self.data is None:
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}  # no state yet, or a corrupt file: start over
            if not isinstance(data, dict) or not isinstance(data.get("sessions"), dict):
                data = {"sessions": {}}
            self.data = data
        return self.data

    def peek(self) -> dict:
        """This session's record, read-only (an empty dict when there is none)."""
        record = self._load()["sessions"].get(self.key)
        return record if isinstance(record, dict) else {}

    def session(self) -> dict:
        """This session's record, for writing: marks the state dirty."""
        sessions = self._load()["sessions"]
        record = sessions.get(self.key)
        if not isinstance(record, dict):
            record = sessions[self.key] = {}
        self.dirty = True
        return record

    def save(self) -> None:
        if not self.dirty or self.data is None:
            return
        sessions = self.data["sessions"]
        record = sessions[self.key]
        record["t"] = time.time()
        fails = record.get("fails")
        if isinstance(fails, dict) and len(fails) > MAX_FAILURES:
            newest = sorted(fails.items(), key=lambda kv: stamp(kv[1]), reverse=True)[:MAX_FAILURES]
            record["fails"] = dict(newest)
        if isinstance(record.get("warned"), list):
            record["warned"] = record["warned"][-MAX_WARNED:]
        if len(sessions) > MAX_SESSIONS:
            self.data["sessions"] = dict(sorted(sessions.items(), key=lambda kv: stamp(kv[1]), reverse=True)[:MAX_SESSIONS])
        folder = self.path.parent
        if not self.in_project:
            folder.mkdir(parents=True, exist_ok=True)
        elif not folder.is_dir():
            return  # the project's .keystone/ went away mid-run: never recreate it
        tmp = folder / f"{self.path.name}.{os.getpid()}.tmp"
        try:
            tmp.write_text(json.dumps(self.data, separators=(",", ":")) + "\n", encoding="utf-8")
            os.replace(tmp, self.path)  # atomic: a parallel hook never reads half a file
        finally:
            tmp.unlink(missing_ok=True)
        if self.in_project:
            import ledger_gate  # the .gitignore helper; imported here, off the read-only path

            ledger_gate.ignore_state_file(folder, STATE_NAME)
        else:
            prune_cache(folder, self.path)


def stamp(record: object) -> float:
    t = record.get("t") if isinstance(record, dict) else None
    return float(t) if isinstance(t, (int, float)) and not isinstance(t, bool) else 0.0


def session_key(event: dict) -> str:
    """Subagents in Claude Code share the session id; their loop-guard counts are kept apart."""
    key = str(event.get("session_id") or "?")
    agent = event.get("agent_id")
    return f"{key}/{agent}" if isinstance(agent, str) and agent else key


# ---- ledger reminder (SessionStart) --------------------------------------------------------

def ledger_open_rows(cwd: Path):
    """(ledger path, its text, all rows, open rows), or None without a ledger."""
    import ledger_gate

    ledger = ledger_gate.find_ledger(cwd)
    if ledger is None:
        return None
    text = ledger_gate.read_ledger(ledger).decode("utf-8-sig", errors="replace")
    rows = ledger_gate.parse_ledger(text)
    return ledger, text, rows, [r for r in rows if r.why]


def age_text(seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    if minutes < 90:
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    return f"{round(minutes / 60)} hours"


def ledger_reminder(event: dict, cwd: Path) -> str | None:
    source = event.get("source")
    if source != "startup" and source not in CONTINUING:
        return None  # "clear": the user started over
    if event.get("permission_mode") == "plan":
        return None  # the agent may not build; the gate stays out of plan mode too
    found = ledger_open_rows(cwd)
    if found is None:
        return None
    ledger, text, rows, open_rows = found
    cfg = load_config(ledger.parent)
    if not enabled(cfg, "ledger_reminder") or not open_rows:
        return None
    import ledger_gate

    shown = ledger_gate.display_path(ledger, cwd)
    if source == "startup":
        hours = number(cfg.get("ledger_reminder_hours"), 0, 24 * 366)
        age = time.time() - ledger.stat().st_mtime
        if age > (DEFAULT_REMINDER_HOURS if hours is None else hours) * 3600:
            return None  # an old ledger: probably not what this new session is about
        head = (
            f"Keystone: this project's completion ledger ({shown}) was updated {age_text(age)} ago and still "
            "has open rows. If this session continues that request, keep building until every row is done or "
            "truly blocked (see the continuance skill); hand large remaining work to subagents rather than stopping."
        )
    else:
        head = (
            f"Keystone: context was {CONTINUING[source]}. This is your completion ledger ({shown}); keep building "
            "until every row is done or truly blocked (see the continuance skill). Hand large remaining work to "
            "subagents rather than stopping."
        )
    lines = [head]
    request = REQUEST_RE.search(text)
    if request:
        req = request.group(1)
        lines.append("Request: " + (req if len(req) <= MAX_REQUEST_CHARS else req[: MAX_REQUEST_CHARS - 3].rstrip() + "..."))
    lines.append(f"Open rows ({len(open_rows)} of {len(rows)}):")
    lines += [f"- #{r.id} {r.requirement or '(no requirement text)'} ({r.why})" for r in open_rows[:MAX_ROWS]]
    if len(open_rows) > MAX_ROWS:
        lines.append(f"- ... and {len(open_rows) - MAX_ROWS} more in {shown}")
    return "\n".join(lines)


def session_start(event: dict, cwd: Path, state: State) -> str | None:
    if event.get("source") == "compact" and state.peek().get("ctx_fired"):
        state.session()["ctx_fired"] = False  # a fresh context: the pressure note may fire again
    model = event.get("model")
    if isinstance(model, str) and "[1m]" in model.lower() and state.peek().get("model") != model:
        state.session()["model"] = model  # the transcript's model id drops the [1m] suffix
    return ledger_reminder(event, cwd)


# ---- context reminder -----------------------------------------------------------------------

def tail_lines(path: Path, size: int) -> tuple[list[bytes], bool]:
    """The complete lines in the last `size` bytes of the file, newest last, and whether that
    was the whole file."""
    with path.open("rb") as f:
        end = f.seek(0, os.SEEK_END)
        start = max(0, end - size)
        f.seek(start)
        data = f.read(end - start)  # keystone: ignore (bounded: at most `size` bytes of the tail)
    lines = data.split(b"\n")
    return (lines[1:] if start else lines), start == 0


def latest_usage(transcript: Path) -> tuple[int, str] | None:
    """(context tokens, model id) of the newest main-chain assistant message, or None when there
    is none in the tail or a compaction came after it (the old numbers no longer apply)."""
    for size in TAIL_BYTES:
        lines, whole = tail_lines(transcript, size)
        for raw in reversed(lines):
            if b"compact_boundary" in raw:
                entry = parse_json(raw)
                if entry.get("type") == "system" and entry.get("subtype") == "compact_boundary":
                    return None
                continue
            if b'"assistant"' not in raw or b'"usage"' not in raw:
                continue
            entry = parse_json(raw)
            message = entry.get("message")
            if entry.get("type") != "assistant" or entry.get("isSidechain") or entry.get("isApiErrorMessage"):
                continue
            if not isinstance(message, dict) or not isinstance(message.get("usage"), dict):
                continue
            model = message.get("model") if isinstance(message.get("model"), str) else ""
            if model == "<synthetic>":
                continue
            usage = message["usage"]
            used = sum(
                v for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
                if isinstance(v := usage.get(k), int) and not isinstance(v, bool)
            )
            if used > 0:
                return used, model
        if whole:
            break
    return None


def parse_json(raw: bytes) -> dict:
    try:
        entry = json.loads(raw)
    except ValueError:
        return {}
    return entry if isinstance(entry, dict) else {}


def model_window(model: str) -> int | None:
    """The context window a model id implies, or None when it says nothing about it."""
    m = model.lower()
    if "[1m]" in m or m.endswith("-1m"):
        return LARGE_WINDOW
    if "claude-fable" in m or "claude-mythos" in m:
        return LARGE_WINDOW
    found = MODEL_RE.search(m)
    if found:
        family, version = found.group(1), (int(found.group(2)), int(found.group(3) or 0))
        if (family != "haiku" and version >= (4, 6)) or (family == "haiku" and version >= (5, 0)):
            return LARGE_WINDOW
        return DEFAULT_WINDOW
    return None


def context_window(cfg: dict, event_limit: object, models: list[object], used: int) -> int:
    override = number(cfg.get("context_limit"), 1000, 1e9)
    if override is None:
        env = os.environ.get("KEYSTONE_CONTEXT_LIMIT", "").strip()
        override = number(int(env), 1000, 1e9) if env.isdigit() else None
    if override is not None:
        return int(override)
    limit = number(event_limit, 1000, 1e9)
    if limit is not None:
        return int(limit)
    window = max((w for m in models if isinstance(m, str) and (w := model_window(m))), default=DEFAULT_WINDOW)
    return LARGE_WINDOW if used > window else window  # more in use than the window: it must be bigger


def measure_context(event: dict) -> tuple[int, object, str] | None:
    """(tokens in use, limit the event states or None, model id)."""
    given = event.get("keystone_context")  # OpenCode: the plugin tracks the tokens itself
    if isinstance(given, dict):
        used = given.get("used")
        if isinstance(used, int) and not isinstance(used, bool) and used > 0:
            model = given.get("model")
            return used, given.get("limit"), model if isinstance(model, str) else ""
        return None
    transcript = event.get("transcript_path")
    if not isinstance(transcript, str) or not transcript:
        return None
    try:
        found = latest_usage(Path(transcript))
    except OSError:  # keystone: ignore (no or unreadable transcript: nothing to measure)
        return None
    return (found[0], None, found[1]) if found else None


def context_note(pct: int, ledger: bool) -> str:
    if ledger:
        return (
            f"Keystone: context is at ~{pct}%. Don't rush or wrap up because of it: compaction keeps "
            ".keystone/ledger.md and you'll be reminded of the open rows. Keep working thoroughly; if the "
            "remaining work is large, hand ledger rows to subagents."
        )
    return (
        f"Keystone: context is at ~{pct}%. Don't rush or wrap up because of it: compaction summarizes the "
        "conversation and the work carries on. Keep working thoroughly; if the remaining work is large, "
        "hand parts of it to subagents."
    )


def has_open_ledger(cwd: Path) -> bool:
    try:
        found = ledger_open_rows(cwd)
    except Exception:  # keystone: ignore (an unreadable ledger only changes the wording)
        return False
    return bool(found and found[3])


def context_reminder(event: dict, cwd: Path, cfg: dict, state: State) -> str | None:
    if not enabled(cfg, "context_reminder") or event.get("agent_id"):
        return None  # a subagent's tool call: the transcript measures its parent, not it
    measured = measure_context(event)
    if measured is None:
        return None
    used, event_limit, model = measured
    record = state.peek()
    window = context_window(cfg, event_limit, [model, record.get("model")], used)
    pct = used * 100 / window
    threshold = number(cfg.get("context_reminder_pct"), 1, 100) or DEFAULT_PCT
    fired = record.get("ctx_fired") is True
    if pct < threshold:
        if fired and pct < threshold / 2:
            state.session()["ctx_fired"] = False  # the context shrank (compaction): re-arm
        return None
    if fired:
        return None
    state.session()["ctx_fired"] = True
    return context_note(round(pct), has_open_ledger(cwd))


# ---- loop guard -----------------------------------------------------------------------------

def bash_outcome(event: dict) -> tuple[bool, str] | None:
    """(failed, the output to fingerprint), or None for an interrupted call."""
    if event.get("is_interrupt") is True:
        return None
    if event.get("hook_event_name") == "PostToolUseFailure":
        error = event.get("error")
        return True, error if isinstance(error, str) else ""
    response = event.get("tool_response")
    if isinstance(response, str):
        return True, response  # a failed call's response is its error text
    if isinstance(response, dict):
        if response.get("interrupted") is True:
            return None
        codes = [response.get(k) for k in ("exit_code", "exitCode", "returnCode", "code")]
        bad = any(isinstance(c, int) and not isinstance(c, bool) and c != 0 for c in codes)
        if response.get("is_error") is True or bad:
            return True, f"{response.get('stdout') or ''}\n{response.get('stderr') or ''}"
    return False, ""


def error_signature(text: str) -> str:
    s = text[-ERROR_TAIL_CHARS:]
    s = TIME_RE.sub("{time}", s)
    s = PATH_RE.sub("{path}", s)
    s = HEX_RE.sub("{hex}", s)
    s = DIGITS_RE.sub("0", s)
    return digest(SPACE_RE.sub(" ", s).strip())


def shown_command(cmd: str) -> str:
    cmd = cmd if len(cmd) <= MAX_CMD_SHOWN else cmd[: MAX_CMD_SHOWN - 3].rstrip() + "..."
    return cmd.replace("`", "'")


def shown_file(path: str, cwd: Path) -> str:
    """The path relative to cwd (resolved, like cwd) when it is inside it, else as given."""
    try:
        rel = os.path.relpath((cwd / path).resolve(), cwd)
    except (ValueError, OSError):  # different drive on Windows, or an unresolvable path
        return path
    return path if rel.startswith("..") else rel.replace(os.sep, "/")


def loop_guard(event: dict, cwd: Path, cfg: dict, state: State) -> str | None:
    if not enabled(cfg, "loop_guard"):
        return None
    tool = event.get("tool_name")
    tool_input = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
    if tool in EDIT_TOOLS:
        target = tool_input.get("file_path") or tool_input.get("notebook_path")
        if event.get("hook_event_name") == "PostToolUse" and isinstance(target, str) and target and state.peek().get("fails"):
            # Only worth remembering once something has failed: then a failure right after this
            # edit may be the same patch-and-retry loop.
            record = state.session()
            edits = [e for e in record.get("edits", []) if isinstance(e, str) and e != target] if isinstance(record.get("edits"), list) else []
            record["edits"] = (edits + [target])[-MAX_EDITS:]
        return None
    command = tool_input.get("command")
    if tool not in SHELL_TOOLS or not isinstance(command, str):
        return None
    cmd = " ".join(command.split())
    outcome = bash_outcome(event)
    if not cmd or outcome is None:
        return None
    failed, output = outcome
    cmd_id = digest(cmd)
    record = state.peek()
    fails = record.get("fails") if isinstance(record.get("fails"), dict) else {}
    if not failed:
        mine = [k for k, v in fails.items() if isinstance(v, dict) and v.get("c") == cmd_id]
        if mine or record.get("edits"):
            record = state.session()
            for k in mine:
                del record["fails"][k]  # it works now: start its count over
            record.pop("edits", None)
        return None

    sig = error_signature(output)
    record = state.session()
    fails = record["fails"] = fails
    edits = record.pop("edits", None)
    keys = [(digest("cmd", cmd_id, sig), {"c": cmd_id}, None)]
    if isinstance(edits, list):
        keys += [(digest("edit", f, sig), {"f": f}, f) for f in edits if isinstance(f, str)]
    hit = None  # the key that reached REPEATS first: "" for the command itself, else the edited file
    for key, extra, edited in keys:
        entry = fails.get(key) if isinstance(fails.get(key), dict) else {}
        n = entry.get("n") if isinstance(entry.get("n"), int) else 0
        fails[key] = {**extra, "s": sig, "n": n + 1, "t": time.time()}
        if n + 1 >= REPEATS and hit is None:
            hit = edited or ""
    warned = record.get("warned") if isinstance(record.get("warned"), list) else []
    record["warned"] = warned
    if hit is None or sig in warned:
        return None
    warned.append(sig)
    if not hit:
        return f"Keystone: `{shown_command(cmd)}` has failed the same way {REPEATS} times. {LOOP_ADVICE}"
    return (
        f"Keystone: the same failure followed each of {REPEATS} rounds of edits to {shown_file(hit, cwd)} "
        f"(latest: `{shown_command(cmd)}`). {LOOP_ADVICE}"
    )


# ---- dispatch -------------------------------------------------------------------------------

def scan_note(event: dict) -> str | None:
    import slop_scan  # compiles its rule set; only edits pay for it

    return slop_scan.hook_message(event)


def guarded(fn, *args) -> str | None:
    """Run one guard; a failure in one never silences the others."""
    try:
        return fn(*args)
    except Exception:  # keystone: ignore (each guard fails silently on its own)
        return None


def handle(event: dict, scan: bool) -> dict | None:
    name = event.get("hook_event_name")
    if name not in ("SessionStart", "PostToolUse", "PostToolUseFailure"):
        return None
    cwd = Path(event.get("cwd") or os.getcwd()).resolve()
    kdir, root = keystone_dir(cwd)
    cfg = load_config(kdir) if kdir is not None else {}
    state = State(state_file(kdir, root), kdir is not None, session_key(event))
    if name == "SessionStart":
        notes = [guarded(session_start, event, cwd, state)]
    else:
        notes = []
        if scan and name == "PostToolUse" and event.get("tool_name") in SCAN_TOOLS:
            notes.append(guarded(scan_note, event))
        notes.append(guarded(loop_guard, event, cwd, cfg, state))
        notes.append(guarded(context_reminder, event, cwd, cfg, state))
    try:
        state.save()
    except OSError:  # keystone: ignore (read-only project: the guards only lose their memory)
        pass
    text = "\n\n".join(n for n in notes if n)
    return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": text}} if text else None


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))  # keystone: ignore (one small hook event)
        out = handle(event, scan="--guards-only" not in args) if isinstance(event, dict) else None
        if out:
            print(json.dumps(out))
    except Exception:  # keystone: ignore (a hook must never break the session: any failure is silent)
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
