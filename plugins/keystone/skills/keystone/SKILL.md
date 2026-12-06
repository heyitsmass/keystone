---
name: keystone
description: "Entry point for the keystone engineering suite. With no arguments, lists the commands; with a question, recommends one; with a task, does the task now with keystone's disciplines loaded. Invoke with /keystone or /keystone <task or question>."
disable-model-invocation: true
argument-hint: "[task or question]"
---

# Keystone

Request: $ARGUMENTS

Keystone is a suite for expert-grade engineering thinking, sized for a solo builder: deliver the core of what's wanted first, verify by running it, and lock things down with tests once the functionality is settled. It has two layers:

- **Disciplines** (load automatically when relevant): `engineering-taste` (the core), `framing`, `prior-art`, `divergence`, `interrogation`, `production-bar`, `decision-records`, `algorithmic-design`, `performance-engineering`, `language-engineering`, `course-correction`, `workload-orchestration`, `data-efficiency`, `continuance`.
- **Commands** (you run them): listed below. Each command orchestrates disciplines; disciplines never call commands.

All commands read `ENGINEERING.md`, `docs/decisions.md` and `docs/design/` when present.

## Commands

| Stage | Command | What it does |
|---|---|---|
| Setup | `/keystone:init` | Interview + discovery; writes `ENGINEERING.md` (constraints, toolchain facts, quality bar, house patterns). Run once per project. |
| Shape | `/keystone:shape <idea>` | Turns a rough idea into a brief: grills you, frames it, writes `docs/design/<name>-brief.md`. |
| Shape | `/keystone:grill <plan or file>` | Interrogates your plan one question at a time until every branch is resolved. |
| Explore | `/keystone:survey <topic>` | Prior-art landscape: libraries, standards, patterns, pitfalls, with currency checks. |
| Explore | `/keystone:diverge <problem>` | Real outside-the-box options via reframing, with a distinctness test. |
| Decide | `/keystone:decide <question>` | Trade-off comparison and a decision-log entry. |
| Design | `/keystone:architect <system>` | Full pipeline: frame → survey → diverge → decide → design doc → build plan. |
| Evaluate | `/keystone:critique <target>` | Scored review on eight dimensions with ranked fixes. Read-only. |
| Evaluate | `/keystone:redteam <target>` | Adversarial pre-mortem: how this fails, gets abused, or doesn't scale. Read-only. |
| Evaluate | `/keystone:measure <target>` | Complexity analysis and benchmarks against alternatives. |
| Improve | `/keystone:harden <target>` | Lock-it-down pass once functionality is settled: failure handling, bounds, tests, observability, security. |
| Improve | `/keystone:deepen <target>` | Structural refactor: replace hand-rolled code with libraries, introduce seams and deep modules. |
| Improve | `/keystone:tune <target> [goal]` | Profile-driven optimization: data structures, toolchain (LTO/PGO/AOT), runtime, memory, concurrency, each verified by benchmark. |
| Build | `/keystone:grammar <language>` | Grammar-first parser for a format, query language or DSL: EBNF/PEG, AST, spans, error recovery, fuzz tests. |
| Build | `/keystone:finish [target]` | Takes half-built work to done: reconstructs the goal, inventories what works by running it, builds every stubbed or missing piece end to end. |
| Steer | `/keystone:checkpoint [area]` | Mid-project design-fitness review: evidence of strain, root cause, continue/refactor/re-architect options for you to choose. |

Narrow targets give better results: a module or directory beats "the whole repo".

## Typical flows

- **New project**: `init` → `shape` → `architect` → build and iterate (run it, adjust) → `checkpoint` if it starts fighting you → `finish` until everything asked for works → `harden` once you like how it works.
- **Existing module you don't trust**: `critique` → `redteam` → `deepen` or `harden` → `measure`.
- **Stuck or stale design**: `diverge` → `decide`.
- **Someone else's plan**: `grill` → `decide`.
- **Slow code**: `measure` → `tune` (→ `checkpoint` if the architecture is the limit).
- **Fragile regex/split parsing**: `grammar`.
- **Project feels like it's fighting you**: `checkpoint` → `decide` → `deepen`.
- **Half-built project, or an agent stopped early with a "next steps" list**: `finish` → `harden`.

## Routing

Decide which of three cases the request above is:

1. **Empty**: print the table and the flows, then stop.
2. **A question about keystone or which command to use** ("what should I run to…", "how do I…"): recommend the best one or two commands in a line each, with the exact text to type, and stop.
3. **Anything else is a task: do it now, here, with keystone loaded.** Don't recommend a command, don't summarise the task back, and don't stop to ask whether to start; the user already did by sending it. In particular, a task that says "no questions", "one pass", "build", "from scratch" or "continue until done" is an instruction to build, never a request for routing.
   - Load `engineering-taste` and `continuance`, plus every discipline whose description fits the task (for a new system: `framing`, `prior-art`, `algorithmic-design`, `decision-records`; for performance: `performance-engineering`; for parsers: `language-engineering`; for concurrency and queues: `workload-orchestration`; for I/O-heavy data: `data-efficiency`).
   - If the task matches one command's purpose (architect, harden, tune, grammar, finish…), follow that command's steps inline: read its definition (in Claude Code, `skills/<command>/SKILL.md` in the keystone plugin folder; in OpenCode, `commands/keystone/<command>.md` in the OpenCode config folder) and apply it here. If you can't find it, apply the disciplines directly.
   - For any multi-step build, write `.keystone/ledger.md` first (per `continuance`) from every requirement in the request, then build until every row is done or truly blocked. Large requests are split across subagents, not cut short.
   - Ask the user only for true blockers (per `continuance`), all at once and early; if the request says questions aren't possible, choose the lowest-regret option, record it in the decision log, and keep building.
