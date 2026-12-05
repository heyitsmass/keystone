---
name: keystone
description: "Entry point and router for the keystone engineering suite. Lists the commands and recommends which to run for a goal. Invoke with /keystone or /keystone <what you want to do>."
disable-model-invocation: true
argument-hint: "[goal or question]"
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

If the request above is empty, print the table and the flows, then stop.

Otherwise, pick the best one or two commands for it, explain the choice in one line, and ask whether to run it. If the request is clearly a direct task (for example "harden src/queue"), tell the user the exact command to type, since one command cannot invoke another directly. Don't start the work yourself from here.
