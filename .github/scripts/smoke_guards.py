#!/usr/bin/env python3
"""Smoke-test keystone_hook.py, the hook behind the session guards: the ledger reminder on
SessionStart, the context reminder and the loop guard on PostToolUse/PostToolUseFailure, and
the slop scan it runs for edits. Runs the script as Claude Code would (event JSON on stdin)
against temp projects and synthetic transcripts. Stdlib only."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "plugins" / "keystone" / "scripts"
HOOK = SCRIPTS / "keystone_hook.py"
sys.path.insert(0, str(SCRIPTS))  # keystone: ignore (sys.path, not a queue)
import keystone_hook  # noqa: E402 (in-process checks: the model id table, where the state goes)

HEAD = "# Completion ledger\nRequest: track my books\n\n| # | Requirement | Status | Evidence / needs |\n|---|---|---|---|\n"
CLOSED_ROWS = "| 1 | Import Bookly CSV | done | ran import: 9 added |\n| 3 | Notion sync | blocked | needs: NOTION_TOKEN |\n"
OPEN_ROWS = "| 2 | Year export | open | |\n| 4 | Shelf view | in-progress | |\n"
SLOPPY = "def f():\n    try:\n        return 1 / 0\n    except:\n        pass\n"  # bare except: rule B1
PERF_LIMIT_S = 0.3
FAIL_OUTPUT = "Exit code 1\nTraceback (most recent call last):\n  File \"{path}\", line {line}, in <module>\nModuleNotFoundError: No module named 'nonexistent_mod_xyz'"


class CheckFailed(Exception):
    pass


def expect(cond: bool, msg: str, proc: subprocess.CompletedProcess[bytes] | None = None) -> None:
    if not cond:
        if proc is not None:
            msg += f"\n  exit={proc.returncode}\n  stdout={proc.stdout!r}\n  stderr={proc.stderr!r}"
        raise CheckFailed(msg)


def run(stdin: str | bytes, *args: str, env: dict | None = None) -> subprocess.CompletedProcess[bytes]:
    data = stdin.encode("utf-8") if isinstance(stdin, str) else stdin
    return subprocess.run(
        [sys.executable, str(HOOK), *args], input=data, capture_output=True, timeout=60, check=False,
        env={**os.environ, **(env or {})},
    )


def hook(event: dict, *args: str, env: dict | None = None) -> str | None:
    """Send one event; return the additionalContext it added, or None when it stayed silent."""
    proc = run(json.dumps(event), *args, env=env)
    expect(proc.returncode == 0 and not proc.stderr, "hook exited non-zero or wrote to stderr", proc)
    out = proc.stdout.decode("utf-8").strip()
    if not out:
        return None
    try:
        data = json.loads(out)
    except json.JSONDecodeError as e:
        raise CheckFailed(f"hook printed invalid JSON: {out!r}") from e
    spec = data.get("hookSpecificOutput", {})
    expect(spec.get("hookEventName") == event["hook_event_name"], f"wrong hookEventName: {data!r}")
    return spec.get("additionalContext")


def project(tmp: Path, name: str, ledger: str | None = None, config: dict | None = None) -> Path:
    root = tmp / name
    (root / ".git").mkdir(parents=True)  # the guards look for .keystone up to the git root
    if ledger is not None or config is not None:
        (root / ".keystone").mkdir()
    if ledger is not None:
        (root / ".keystone" / "ledger.md").write_text(ledger, encoding="utf-8")
    if config is not None:
        (root / ".keystone" / "config.json").write_text(json.dumps(config), encoding="utf-8")
    return root


def cached(root: Path) -> Path:
    """The cache file holding the state of a project that has no .keystone/ (KEYSTONE_CACHE_DIR)."""
    return keystone_hook.state_file(None, root)


def no_keystone(root: Path, what: str) -> None:
    expect(not (root / ".keystone").exists(), f"{what}: the guards created .keystone/ in a project that had none")


def age(path: Path, seconds: float) -> None:
    when = time.time() - seconds
    os.utime(path, (when, when))


def assistant(used: int, model: str, **extra: object) -> str:
    usage = {"input_tokens": 3, "cache_read_input_tokens": used - 1003, "cache_creation_input_tokens": 1000, "output_tokens": 50}
    entry = {"type": "assistant", "isSidechain": False, "message": {"model": model, "role": "assistant", "usage": usage,
             "content": [{"type": "tool_use", "id": "t", "name": "Bash", "input": {}}]}, **extra}
    return json.dumps(entry, separators=(",", ":"))


def transcript(path: Path, used: int, model: str = "claude-haiku-4-5", after: list[str] | None = None) -> Path:
    lines = [json.dumps({"type": "user", "message": {"role": "user", "content": "build the tracker"}}), assistant(used, model)]
    path.write_text("\n".join(lines + (after or [])) + "\n", encoding="utf-8")
    return path


def tool_event(cwd: Path, tpath: Path | str = "", session: str = "s1", name: str = "PostToolUse", tool: str = "Read",
               **extra: object) -> dict:
    return {"session_id": session, "transcript_path": str(tpath), "cwd": str(cwd), "hook_event_name": name,
            "tool_name": tool, "tool_input": {}, "tool_response": {}, **extra}


def start(cwd: Path, source: str, session: str = "s1", **extra: object) -> dict:
    return {"session_id": session, "transcript_path": "", "cwd": str(cwd), "hook_event_name": "SessionStart",
            "source": source, **extra}


def bash_fail(cwd: Path, command: str, output: str, session: str = "s1", **extra: object) -> str | None:
    return hook(tool_event(cwd, session=session, name="PostToolUseFailure", tool="Bash",
                           tool_input={"command": command, "description": "x"}, error=output, **{"is_interrupt": False, **extra}))


def bash_ok(cwd: Path, command: str, session: str = "s1") -> str | None:
    return hook(tool_event(cwd, session=session, tool="Bash", tool_input={"command": command},
                           tool_response={"stdout": "ok", "stderr": "", "interrupted": False, "isImage": False}))


def edit(cwd: Path, path: str, session: str = "s1") -> str | None:
    return hook(tool_event(cwd, session=session, tool="Edit", tool_input={"file_path": path, "old_string": "a", "new_string": "b"},
                           tool_response={"filePath": path}))


def check_ledger_reminder(tmp: Path, done: list[str]) -> None:
    p = project(tmp, "remind", HEAD + CLOSED_ROWS + OPEN_ROWS)
    (p / "src").mkdir()
    note = hook(start(p / "src", "compact"))  # from a subdirectory: finds the ledger at the git root
    expect(note is not None and note.startswith("Keystone: context was compacted."), f"compact: no reminder: {note!r}")
    expect("Request: track my books" in note and "Open rows (2 of 4):" in note, f"request line / row count missing: {note!r}")
    expect("- #2 Year export (open)" in note and "- #4 Shelf view (in-progress)" in note, f"open rows missing: {note!r}")
    expect("#1 " not in note and "#3 " not in note, f"closed rows listed: {note!r}")
    expect("continuance skill" in note and "subagents" in note and "../.keystone/ledger.md" in note, f"guidance or path missing: {note!r}")
    resumed = hook(start(p, "resume"))
    expect(resumed is not None and resumed.startswith("Keystone: context was resumed."), f"resume: {resumed!r}")
    age(p / ".keystone" / "ledger.md", 30 * 24 * 3600)  # compaction doesn't care how old the ledger is
    expect(hook(start(p, "compact")) is not None, "compact with an old ledger: expected a reminder (same session continuing)")
    expect(hook(start(p, "clear")) is None, "clear: expected nothing")
    expect(hook(start(p, "compact", permission_mode="plan")) is None, "plan mode: expected nothing")
    done.append("compact/resume remind with request and open rows (any ledger age), not on clear or in plan mode")

    expect(hook(start(project(tmp, "closed", HEAD + CLOSED_ROWS), "compact")) is None, "all rows closed: expected nothing")
    expect(hook(start(project(tmp, "none"), "compact")) is None, "no ledger: expected nothing")
    done.append("closed or missing ledger: silent")

    p = project(tmp, "startup", HEAD + OPEN_ROWS)
    ledger = p / ".keystone" / "ledger.md"
    age(ledger, 2 * 3600)
    note = hook(start(p, "startup"))
    expect(note is not None and "updated 2 hours ago" in note and "#2 Year export" in note, f"fresh ledger on startup: {note!r}")
    age(ledger, 25 * 3600)
    expect(hook(start(p, "startup")) is None, "ledger older than 24h on startup: expected nothing")
    (p / ".keystone" / "config.json").write_text('{"ledger_reminder_hours": 48}', encoding="utf-8")
    expect(hook(start(p, "startup")) is not None, "ledger_reminder_hours=48: a 25h-old ledger should be reminded")
    done.append("startup: only a ledger updated within ledger_reminder_hours (24, configurable)")

    many = HEAD + "".join(f"| {i} | Feature {i} | open | |\n" for i in range(1, 21))
    note = hook(start(project(tmp, "many", many), "compact"))
    expect(note is not None and "#15 Feature 15" in note and "#16 " not in note and "and 5 more" in note, f"expected 15 rows and '5 more': {note!r}")
    done.append("lists at most 15 rows")

    p = project(tmp, "remind-off", HEAD + OPEN_ROWS, {"ledger_reminder": False})
    expect(hook(start(p, "compact")) is None, "ledger_reminder=false: expected nothing")
    done.append("ledger_reminder opt-out")


def check_context(tmp: Path, done: list[str]) -> None:
    p = project(tmp, "ctx")
    t = tmp / "ctx.jsonl"
    transcript(t, 100_000)  # claude-haiku-4-5: 200K window, 50%
    expect(hook(tool_event(p, t)) is None, "50% of the window: expected nothing")
    transcript(t, 160_000)  # 80%
    note = hook(tool_event(p, t))
    expect(note is not None and "context is at ~80%" in note and "Don't rush" in note, f"80%: expected the reminder: {note!r}")
    expect(".keystone/ledger.md" not in note, f"no ledger, but the reminder mentions one: {note!r}")
    expect(hook(tool_event(p, t)) is None, "second call at 80%: expected nothing (once per session)")
    expect(hook(tool_event(p, t, name="PostToolUseFailure", tool="Bash", error="x")) is None, "a failure at 80%: still once")
    expect(hook(start(p, "compact")) is None, "compact without a ledger: no output")
    note = hook(tool_event(p, t))
    expect(note is not None and "~80%" in note, f"after compaction the reminder should fire again: {note!r}")
    expect(hook(tool_event(p, t, session="s2")) is not None, "a new session gets its own reminder")
    transcript(t, 30_000)
    expect(hook(tool_event(p, t, session="s2")) is None, "context shrank: expected nothing")
    transcript(t, 160_000)
    expect(hook(tool_event(p, t, session="s2")) is not None, "after the context shrank below half the threshold, it re-arms")
    no_keystone(p, "context reminder")
    state = json.loads(cached(p).read_text(encoding="utf-8"))
    expect(set(state["sessions"]) == {"s1", "s2"}, f"state not keyed by session: {state!r}")
    done.append("context reminder: silent at 50%, once at 80%, again after compaction or a shrink, per session")

    p = project(tmp, "ctx-ledger", HEAD + OPEN_ROWS)
    (p / ".keystone" / ".gitignore").write_text("ledger-gate.json\n", encoding="utf-8")
    note = hook(tool_event(p, transcript(tmp / "ctx-ledger.jsonl", 170_000)))
    expect(note is not None and "~85%" in note and ".keystone/ledger.md" in note and "open rows" in note, f"ledger mention: {note!r}")
    expect((p / ".keystone" / ".gitignore").read_text(encoding="utf-8") == "ledger-gate.json\nhook-state.json\n",
           "an existing .keystone/.gitignore should only get hook-state.json appended")
    done.append("mentions the ledger only when one has open rows; .gitignore appended")

    def fires(name: str, used: int, model: str, config: dict | None = None, env: dict | None = None,
              hint: str | None = None) -> str | None:
        q = project(tmp, name, config=config)
        if hint:
            hook(start(q, "startup", model=hint))
        return hook(tool_event(q, transcript(tmp / f"{name}.jsonl", used, model)), env=env)

    expect(fires("opus46", 300_000, "claude-opus-4-6") is None, "claude-opus-4-6 has a 1M window: 30% should be silent")
    expect(fires("opus55", 650_000, "claude-opus-5-5") is None, "claude-opus-5-5: 65% of 1M should be silent")
    expect(fires("opus55-high", 750_000, "claude-opus-5-5") is not None, "claude-opus-5-5: 75% of 1M should fire")
    expect(fires("sonnet45", 150_000, "claude-sonnet-4-5-20250929") is not None, "claude-sonnet-4-5: 200K window, 75% should fire")
    expect(fires("sonnet45-1m", 150_000, "claude-sonnet-4-5-20250929", hint="claude-sonnet-4-5[1m]") is None,
           "SessionStart model with [1m]: 15% of 1M should be silent")
    expect(fires("unknown-big", 400_000, "some-model") is None, "more than 200K in use means a 1M window: 40% should be silent")
    note = fires("limit-cfg", 60_000, "claude-opus-5-5", config={"context_limit": 80_000})
    expect(note is not None and "~75%" in note, f"context_limit=80000: expected ~75%: {note!r}")
    note = fires("limit-env", 60_000, "claude-opus-5-5", env={"KEYSTONE_CONTEXT_LIMIT": "80000"})
    expect(note is not None and "~75%" in note, f"KEYSTONE_CONTEXT_LIMIT=80000: expected ~75%: {note!r}")
    expect(fires("pct-cfg", 100_000, "claude-haiku-4-5", config={"context_reminder_pct": 40}) is not None, "context_reminder_pct=40: 50% should fire")
    expect(fires("ctx-off", 190_000, "claude-haiku-4-5", config={"context_reminder": False}) is None, "context_reminder=false: expected nothing")
    done.append("window from the model id ([1m], 4.6+/5.x families, >200K used), context_limit/env/pct overrides, opt-out")

    table = {
        "claude-opus-4-6": 1_000_000, "claude-opus-4-6[1m]": 1_000_000, "claude-sonnet-4-6": 1_000_000,
        "claude-sonnet-4-5-20250929": 200_000, "claude-sonnet-4-5-20250929[1m]": 1_000_000, "claude-opus-4-20250514": 200_000,
        "claude-haiku-4-5": 200_000, "claude-haiku-5-5": 1_000_000, "claude-fable-5-2": 1_000_000, "claude-mythos-5-1": 1_000_000,
        "us.anthropic.claude-opus-4-8-v1:0": 1_000_000, "claude-3-7-sonnet-20250219": None, "big-pickle": None,
    }
    wrong = {m: (keystone_hook.model_window(m), w) for m, w in table.items() if keystone_hook.model_window(m) != w}
    expect(not wrong, f"model_window: {wrong!r}")
    done.append("1M model id detection")

    p = project(tmp, "ctx-compacted")
    boundary = json.dumps({"type": "system", "subtype": "compact_boundary", "content": "Conversation compacted"})
    t = transcript(tmp / "compacted.jsonl", 190_000, after=[boundary])
    expect(hook(tool_event(p, t)) is None, "a compaction after the last assistant message: old usage no longer applies")
    noise = [assistant(195_000, "claude-haiku-4-5", isSidechain=True), assistant(0, "<synthetic>"),
             json.dumps({"type": "user", "message": {"content": '"assistant" "usage" compact_boundary'}})]
    t = transcript(tmp / "noise.jsonl", 20_000, after=noise)
    expect(hook(tool_event(p, t)) is None, "sidechain/synthetic/user lines must not count as the latest usage")
    expect(hook(tool_event(p, t, agent_id="a1")) is None, "subagent tool calls are not measured")
    done.append("compaction boundary, sidechain, synthetic and subagent entries ignored")


def check_loop_guard(tmp: Path, done: list[str]) -> None:
    p = project(tmp, "loop")
    cmd = 'python -c  "import nonexistent_mod_xyz"'
    outs = [bash_fail(p, cmd if i % 2 else cmd.replace("  ", " "), FAIL_OUTPUT.format(path=f"/tmp/run{i}/x.py", line=i + 1))
            for i in range(4)]
    expect(outs[0] is None and outs[1] is None, f"2 identical failures: expected nothing: {outs[:2]!r}")
    expect(outs[2] is not None and outs[2].startswith('Keystone: `python -c "import nonexistent_mod_xyz"` has failed the same way 3 times.')
           and "root cause" in outs[2] and "course-correction" in outs[2], f"3rd failure: expected the loop note: {outs[2]!r}")
    expect(outs[3] is None, f"4th failure: expected nothing (once per signature): {outs[3]!r}")
    no_keystone(p, "loop guard")
    done.append("same command + same error (paths/digits normalized, whitespace collapsed): silent twice, note on the 3rd, then silent")

    other = "Exit code 2\nSyntaxError: invalid syntax"
    expect(bash_fail(p, cmd, other) is None and bash_fail(p, cmd, other) is None, "a different error starts its own count")
    note = bash_fail(p, cmd, other)
    expect(note is not None and "failed the same way 3 times" in note, f"3rd of the different error: expected a note: {note!r}")
    done.append("different error: separate count")

    p = project(tmp, "loop-reset")
    bash_fail(p, "npm test", "Exit code 1\nFAIL a.test.js")
    bash_fail(p, "npm test", "Exit code 1\nFAIL a.test.js")
    expect(bash_ok(p, "npm test") is None, "success: no output")
    expect(bash_fail(p, "npm test", "Exit code 1\nFAIL a.test.js") is None, "after a success the count starts over")
    done.append("a success resets the command's count")

    p = project(tmp, "loop-patch")
    sig = "Exit code 1\nAssertionError: expected 3, got 2"
    bash_fail(p, "pytest -x", sig)
    notes = []
    for i, run_cmd in enumerate(("pytest -x -q", "python -m pytest tests/test_a.py", "pytest tests -k a")):
        expect(edit(p, str(p / "src" / "calc.py")) is None, "edit: no output")
        notes.append(bash_fail(p, run_cmd, sig))
    expect(notes[:2] == [None, None], f"patch loop: expected nothing for the first 2 rounds: {notes!r}")
    expect(notes[2] is not None and "3 rounds of edits to src/calc.py" in notes[2] and "pytest tests -k a" in notes[2],
           f"patch loop: expected a note naming the file on the 3rd edit+failure: {notes[2]!r}")
    done.append("patch-retry loop: edit then the same failure 3 times, across different commands")

    p = project(tmp, "loop-shapes")
    legacy = [hook(tool_event(p, tool="Bash", tool_input={"command": "make"}, tool_response="Exit code 2\nmake: *** [all] Error 2"))
              for _ in range(3)]
    expect(legacy[2] is not None and "`make`" in legacy[2], f"string tool_response counts as a failure: {legacy!r}")
    coded = [hook(tool_event(p, tool="Bash", tool_input={"command": "cargo build"},
                             tool_response={"stdout": "", "stderr": "error[E0432]: unresolved import", "exit_code": 101}))
             for _ in range(3)]
    expect(coded[2] is not None and "`cargo build`" in coded[2], f"non-zero exit_code counts as a failure: {coded!r}")
    interrupted = [bash_fail(p, "sleep 100", "Interrupted", is_interrupt=True) for _ in range(3)]
    expect(interrupted == [None, None, None], "interrupts are not failures")
    sub = [bash_fail(p, "go vet", "Exit code 1\nvet: x", agent_id=a) for a in ("a1", "a2", "a1", "a2")]
    expect(sub == [None, None, None, None], f"subagents count apart from each other: {sub!r}")
    done.append("legacy string/exit-code responses count; interrupts don't; subagents counted apart")

    p = project(tmp, "loop-off", config={"loop_guard": False})
    expect([bash_fail(p, "make", "Exit code 2\nboom") for _ in range(3)] == [None, None, None], "loop_guard=false: expected nothing")
    expect(not (p / ".keystone" / "hook-state.json").exists(), "loop_guard=false: no state written")
    done.append("loop_guard opt-out")

    p = project(tmp, "loop-bounds")
    for i in range(60):
        bash_fail(p, f"cmd{chr(97 + i % 26)}{i // 26}", f"Exit code 1\nerror {chr(97 + i % 26)}")
    for i in range(23):
        bash_fail(p, "x", "Exit code 1\ny", session=f"other{i}")
    no_keystone(p, "loop bounds")
    state = json.loads(cached(p).read_text(encoding="utf-8"))
    sizes = {k: len(v.get("fails", {})) for k, v in state["sessions"].items()}
    expect(len(sizes) <= 20 and max(sizes.values()) <= 50, f"state not bounded: {len(sizes)} sessions, sizes {sizes!r}")
    done.append("state bounded (20 sessions, 50 entries each)")


def check_scan_and_robustness(tmp: Path, done: list[str]) -> None:
    p = project(tmp, "scan")
    (p / "sloppy.py").write_text(SLOPPY, encoding="utf-8")
    ev = tool_event(p, tool="Write", tool_input={"file_path": str(p / "sloppy.py"), "content": SLOPPY})
    note = hook(ev)
    expect(note is not None and "keystone slop scan" in note and "B1" in note, f"edit: expected slop findings: {note!r}")
    expect(hook(ev, "--guards-only") is None, "--guards-only: expected no scan")
    no_keystone(p, "slop scan")
    (p / ".keystone").mkdir()
    (p / ".keystone" / "config.json").write_text('{"scan_on_edit": false}', encoding="utf-8")
    expect(hook(ev) is None, "scan_on_edit=false: expected no scan")
    done.append("slop scan on Write/Edit (not with --guards-only, honors scan_on_edit)")

    p = project(tmp, "corrupt", HEAD + OPEN_ROWS)
    (p / ".keystone" / "config.json").write_text("{not json", encoding="utf-8")
    (p / ".keystone" / "hook-state.json").write_text("[1, 2", encoding="utf-8")
    expect(hook(start(p, "compact")) is not None, "corrupt config/state: the reminder should still work")
    expect([bash_fail(p, "make", "Exit code 2\nboom") for _ in range(3)][2] is not None, "corrupt state: the loop guard should start over")
    for garbage in (b"", b"not json", b"[1, 2]", b'{"cwd": 42, "hook_event_name": "PostToolUse"}', b"\xff\xfe\x00",
                    b'{"cwd": "\\u0000", "hook_event_name": "SessionStart", "source": "compact"}',
                    b'{"hook_event_name": "PostToolUse", "transcript_path": 7, "tool_name": "Bash", "tool_input": {"command": 3}}'):
        proc = run(garbage)
        expect(proc.returncode == 0 and not proc.stdout.strip() and not proc.stderr, f"garbage stdin {garbage!r}: expected silence", proc)
    done.append("corrupt config/state and garbage stdin never crash")


def check_state_location(tmp: Path, done: list[str]) -> None:
    cache = Path(os.environ["KEYSTONE_CACHE_DIR"])
    expect(cache.is_dir(), "the earlier checks should have created the cache dir (and its parents)")
    p = project(tmp, "where")
    (p / "src").mkdir()
    old, recent, other = cache / "hook-state-00000000000000ff.json", cache / "hook-state-00000000000000fe.json", cache / "notes.txt"
    for f in (old, recent, other):
        f.write_text("{}\n", encoding="utf-8")
    age(old, 15 * 24 * 3600)
    age(recent, 13 * 24 * 3600)
    age(other, 30 * 24 * 3600)
    expect(bash_fail(p, "make", "Exit code 2\nboom") is None, "1st failure: no output")
    expect(bash_fail(p / "src", "make", "Exit code 2\nboom") is None, "2nd failure: no output")
    note = bash_fail(p / "src", "make", "Exit code 2\nboom")
    expect(note is not None and "`make`" in note, f"the guards should work without .keystone/ (cache state, keyed by the git root): {note!r}")
    no_keystone(p, "state location")
    expect(cached(p).is_file() and cached(p).parent == cache, f"expected the state in the cache dir: {sorted(cache.iterdir())!r}")
    expect(not old.exists() and recent.exists() and other.exists(),
           "pruning: a cache file untouched for 15 days goes; one 13 days old and non-state files stay")
    done.append("no .keystone/ created: state in KEYSTONE_CACHE_DIR keyed by the project root, 14-day prune")

    q = project(tmp, "where-in", config={})
    before = set(cache.iterdir())
    bash_fail(q, "make", "Exit code 2\nboom")
    expect((q / ".keystone" / "hook-state.json").is_file(), "a project with .keystone/ keeps its state there")
    expect((q / ".keystone" / ".gitignore").read_text(encoding="utf-8") == "hook-state.json\n", "hook-state.json should be git-ignored")
    expect(set(cache.iterdir()) == before, "a project with .keystone/ should not touch the cache")
    done.append("an existing .keystone/ keeps the state (git-ignored)")

    saved = dict(os.environ)
    try:
        del os.environ["KEYSTONE_CACHE_DIR"]
        if os.name == "nt":
            os.environ["LOCALAPPDATA"] = str(tmp / "localappdata")
            want = {tmp / "localappdata" / "keystone"}
        elif sys.platform == "darwin":
            want = {Path.home() / "Library" / "Caches" / "keystone"}
        else:
            os.environ["XDG_CACHE_HOME"] = "relative/ignored"
            expect(keystone_hook.cache_dir() == Path.home() / ".cache" / "keystone", "a relative XDG_CACHE_HOME is ignored")
            os.environ["XDG_CACHE_HOME"] = str(tmp / "xdg")
            want = {tmp / "xdg" / "keystone"}
        expect({keystone_hook.cache_dir()} == want, f"default cache dir: {keystone_hook.cache_dir()} (expected {want})")
    finally:
        os.environ.clear()
        os.environ.update(saved)
    done.append("per-OS default cache dir")


def check_no_stray_keystone(tmp: Path, done: list[str]) -> None:
    """Across every project above: each .keystone/ holds a ledger or config the test wrote itself."""
    made = [d for d in tmp.glob("*/.keystone") if not {f.name for f in d.iterdir()} & {"ledger.md", "config.json"}]
    expect(not made, f"the guards created .keystone/ folders: {made!r}")
    done.append(f"no stray .keystone/ in {len(list(tmp.glob('*/.git')))} test projects")


def check_performance(tmp: Path, done: list[str]) -> None:
    p = project(tmp, "perf")
    t = tmp / "big.jsonl"
    filler = json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "x" * 4000}]}})
    block = "\n".join([filler] * 256) + "\n"
    with t.open("w", encoding="utf-8") as f:
        while f.tell() < 50 * 1024 * 1024:
            f.write(block)
        f.write(assistant(120_000, "claude-haiku-4-5") + "\n" + filler + "\n")
    ev = tool_event(p, t, tool="Bash", tool_input={"command": "ls"}, tool_response={"stdout": "", "stderr": ""})
    best = float("inf")
    for _ in range(3):
        began = time.perf_counter()
        note = hook(ev)
        best = min(best, time.perf_counter() - began)
        expect(note is None, f"60% of the window: expected nothing: {note!r}")
    expect(best < PERF_LIMIT_S, f"PostToolUse on a 50 MB transcript took {best * 1000:.0f} ms (limit {PERF_LIMIT_S * 1000:.0f} ms)")
    done.append(f"PostToolUse on a 50 MB transcript: {best * 1000:.0f} ms")


def main() -> int:
    done: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["KEYSTONE_CACHE_DIR"] = str(Path(tmp) / "cache" / "keystone")  # never the real per-user cache
        try:
            for check in (check_ledger_reminder, check_context, check_loop_guard, check_scan_and_robustness,
                          check_state_location, check_performance, check_no_stray_keystone):
                check(Path(tmp), done)
        except CheckFailed as e:
            print(f"smoke_guards: FAIL: {e}", file=sys.stderr)
            return 1
    print(f"smoke_guards: OK ({'; '.join(done)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
