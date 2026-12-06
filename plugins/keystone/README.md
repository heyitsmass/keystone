# keystone

Expert-grade engineering thinking for coding agents, sized for solo builders and side projects.

Agents tend to fail the same ways on serious work: they solve the instance instead of the problem class, build from stale memory, invent constraints nobody stated, hand-roll what a library already does, call a paraphrase "outside the box", call it "done" with no evidence, or stop halfway with a list of what's left. Keystone is a set of disciplines and commands that make the better path the default, and make it visible.

It assumes one person building something in their free time: no team process, few moving parts, cheap to run. It is delivery-first: build the core of what's wanted and verify it by running it; write tests once the functionality is settled (`/keystone:harden`), not while the design is still moving.

## Install

```
/plugin install keystone --marketplace heyitsmass/keystone
```

### OpenCode

From a clone of the repo (Python 3.10+; `python` instead of `python3` on Windows):

```
python3 opencode/install.py                      # every project: ~/.config/opencode
python3 opencode/install.py --project ~/my-app   # one project: ~/my-app/.opencode
python3 opencode/install.py --uninstall          # remove it again (add --project if you used it)
```

It generates the OpenCode install from this folder: disciplines become skills, commands become `/keystone/<name>` (`/keystone:shape` here is `/keystone/shape` there, and `/keystone` is still the menu), the scanner hook becomes an OpenCode plugin that appends findings to edit results, and the ledger gate a plugin that re-prompts an idle session while its ledger has open rows. Re-run after updating the repo; `--dry-run` shows what it would change.

## Layers

**Core** — `engineering-taste`: the stance, shared vocabulary (problem class, canonical primitive, stated/discovered/assumed constraints, structural alternative, deep module, seam, P0-P3), and the engineering-slop catalog.

**Disciplines** (model-invoked; load automatically when relevant):

| Skill | Forces |
|---|---|
| `framing` | Name the problem class, find the canonical primitive, sort constraints into stated / discovered / assumed. |
| `prior-art` | Research what exists *now*; build vs. adopt vs. wrap; named patterns. |
| `divergence` | Baseline first, attack assumptions with reframes, distinctness test, deliberate convergence. |
| `interrogation` | Walk the decision tree one high-leverage question at a time, with recommended answers; investigate before asking. |
| `production-bar` | Failure modes, bounds, performance evidence, tests that bite, operability, security, honest completion. |
| `decision-records` | Trade-off comparisons and a lightweight `docs/decisions.md` log. |
| `algorithmic-design` | Operation profile first, then data structure and algorithm paradigm, with costs and rejected alternatives. |
| `performance-engineering` | Profile first; toolchain (LTO/PGO/AOT), runtime, memory and concurrency levers; current language idioms. |
| `language-engineering` | Grammars over regex: parsing technique selection, typed ASTs with spans, IRs, interpreters, DSLs, fuzzing. |
| `course-correction` | Continuous refactoring, design tripwires, and checkpoints that put direction changes to the user instead of patching around them. |
| `workload-orchestration` | Latency lanes (inline, queued, batch, precomputed), bounded queues and worker pools over raw threads, priorities and backpressure. |
| `data-efficiency` | Streaming over loading, reuse over recompute, deliberate serialization (Protobuf, Arrow/Parquet, MessagePack...), caches with full lifecycles. |
| `continuance` | Done means the whole request works end to end: a completion ledger in `.keystone/ledger.md`, a strict test for "blocked", blockers asked for early, scaling out to subagents instead of stopping, a final audit, and no "next steps" or "known gaps" list of unbuilt requested features. |

**Commands** (user-invoked; orchestrate disciplines). Run `/keystone` for the menu.

| Command | Does |
|---|---|
| `/keystone:init` | Discovers toolchain and conventions, asks only what it can't discover, writes `ENGINEERING.md`. |
| `/keystone:shape <idea>` | Idea → brief in `docs/design/`. |
| `/keystone:grill <plan>` | Relentless one-question-at-a-time interview until the plan is resolved. |
| `/keystone:survey <topic>` | Prior-art landscape with currency checks and sources. |
| `/keystone:diverge <problem>` | Six-plus structurally different options, distinctness-tested, with a recommendation. |
| `/keystone:decide <question>` | Evidence-backed trade-off comparison and a decision-log entry. |
| `/keystone:architect <system>` | Full pipeline: frame → research → options → decision log → self-grill → design doc → walking-skeleton plan. |
| `/keystone:critique <target>` | Scored eight-dimension review with ranked findings. Read-only. |
| `/keystone:redteam <target>` | Pre-mortem across failure, abuse, scale, ops, change. Read-only. |
| `/keystone:measure <target>` | Complexity analysis and real benchmarks against alternatives. |
| `/keystone:harden <target>` | Lock-it-down pass once functionality is settled: production bar plus tests that fail without each fix. |
| `/keystone:deepen <target>` | Behavior-preserving structural refactor: libraries over hand-rolled code, seams, deep modules. |
| `/keystone:tune <target> [goal]` | Profile-driven optimization, one lever at a time, each kept only with benchmark evidence. |
| `/keystone:grammar <language>` | Grammar-first parser: EBNF/PEG, technique choice, typed AST, error recovery, golden/round-trip/fuzz tests. |
| `/keystone:checkpoint [area]` | Mid-project design-fitness review that ends with you choosing continue / refactor / re-architect. |
| `/keystone:finish [target]` | Takes half-built work to done: reconstructs the goal, runs what exists, ledgers every requirement, builds each stubbed or missing piece end to end. |

Convention (borrowed from mattpocock/skills): commands may load disciplines; disciplines never call commands; commands don't call each other, they recommend the next one.

## Project context

Commands read, in order of authority: what the user says, `ENGINEERING.md` (from `/keystone:init`), `docs/decisions.md`, `docs/design/`, then the code itself. `ENGINEERING.md` has an "Explicitly NOT constraints" section so phantom constraints get ruled out once and stay out.

## Slop scanner

`scripts/slop_scan.py` is a stdlib-only, deterministic scanner for the mechanical tells (swallowed errors, missing timeouts, sleep-retry loops, placeholders, injection-prone SQL/shell, hard-coded secrets, disabled TLS verification, weak hashes, hand-rolled CSV/HTML parsing, old language targets in manifests, lists used as queues, whole-file loads, unbounded caches, thread-per-item and unbounded gather). It covers Python, JS/TS, Go, Rust, C#, Java and others.

```
python scripts/slop_scan.py src/ [--format json] [--min-severity P1] [--strict]
```

- Runs automatically as a `PostToolUse` hook on Write/Edit and feeds findings (P0-P2, max 10) back to the agent. Disable per project with `.keystone/config.json`: `{"scan_on_edit": false}`.
- `--strict` exits 1 on P0/P1 for CI.
- Suppress an intended line with a `keystone: ignore` comment.
- It is heuristic. Design-level slop (wrong problem class, missing alternatives, stale research) is the disciplines' job.

## Ledger gate

`scripts/ledger_gate.py` is a `Stop` hook. While `.keystone/ledger.md`, the completion ledger the `continuance` discipline keeps, has open rows, it won't let the agent end its turn: it lists the open rows and says how a row may be closed (done with evidence, blocked on a `needs:` only you can supply, or out of scope because you said so). It only activates when that file exists and was written during the current session (a ledger left over from an earlier request doesn't count), stays out of plan mode and of turns waiting on background subagents, and gives up after three blocked stops with the ledger unchanged, so it can't trap a session. Its bookkeeping goes in `.keystone/ledger-gate.json`, which it adds to `.keystone/.gitignore`. Turn it off per project with `.keystone/config.json`: `{"ledger_gate": false}`. In OpenCode a plugin runs the same script when a session goes idle and sends the reason back as the next prompt (not under one-shot `opencode run`, which exits first).

Requires `python` on PATH for the scanner, the gate and their hooks.

## Layout

```
keystone/
├── .claude-plugin/plugin.json
├── hooks/hooks.json
├── scripts/slop_scan.py, ledger_gate.py, fixtures/
└── skills/
    ├── engineering-taste/  framing/  prior-art/  divergence/
    ├── interrogation/  production-bar/  decision-records/
    ├── algorithmic-design/  performance-engineering/
    ├── language-engineering/  course-correction/
    ├── workload-orchestration/  data-efficiency/  continuance/
    └── keystone/ init/ shape/ grill/ survey/ diverge/ decide/
        architect/ critique/ redteam/ measure/ tune/ harden/
        deepen/ grammar/ checkpoint/ finish/
```

## License

MIT — see [LICENSE](LICENSE).
