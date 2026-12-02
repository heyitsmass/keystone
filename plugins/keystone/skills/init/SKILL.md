---
name: init
description: "Set up keystone for a project. Discovers the real toolchain and conventions, asks only what can't be discovered, and writes ENGINEERING.md, which every keystone command reads. Invoke with /keystone:init."
disable-model-invocation: true
argument-hint: "[optional notes about the project]"
---

# /keystone:init

Notes from the user: $ARGUMENTS

`ENGINEERING.md` exists so that later work never invents constraints or forgets real ones. It records facts and decisions, not prose.

## 1. Discover first (no questions yet)

Read and run what's cheap:
- Manifests and lockfiles (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `*.csproj`, `pom.xml`, `CMakeLists.txt`...), CI config, Dockerfiles, `.tool-versions`, `.nvmrc`, `rust-toolchain`, `global.json`.
- Installed toolchain versions (`--version` for each relevant tool).
- `CLAUDE.md`, README, CONTRIBUTING, existing decision logs (`docs/decisions.md`, `docs/adr/`).
- Code structure: top-level layout, test framework, lint/format config, logging and error-handling conventions, the dependencies doing the heavy lifting.

If `ENGINEERING.md` already exists, read it and treat this run as an update: show what changed, don't overwrite silently.

## 2. Ask only what discovery can't answer

Use the `interrogation` discipline, in one compact batch rather than a long session:
- What is this for, and who uses it (just you, friends, the public)? Expected lifetime: weekend experiment, ongoing hobby project, or something others will depend on?
- What you want out of it: ship something usable, learn a technology, or both? (This changes which options are "best".)
- Real constraints you've chosen: platforms it runs on, where it's hosted and what you're willing to pay (free tier?), languages or tools you want to use or learn, hardware it must run on.
- Quality bar: prototype, solid, or must-not-lose-data? Any performance targets that matter to you.
- Non-goals.

Offer a recommended answer for each, based on what you discovered. Greenfield with no answers: default to current stable toolchains and say so.

## 3. Write `ENGINEERING.md`

Keep it under ~80 lines. Facts, not essays.

```markdown
# Engineering context

## Purpose
<one or two lines; lifetime: experiment | ongoing project | others depend on it; goal: ship | learn | both>

## Constraints
### Stated (binding)
- ...
### Discovered (binding, verified <date>)
- <tool> <version> (from <source>)
### Explicitly NOT constraints
- <things an agent might wrongly assume, e.g. "no need to support Python < 3.12">

## Quality bar
- Level: prototype | solid | must-not-lose-data
- Targets: <latency/throughput/availability, if any>
- Required for "done": <tests, lint, types, docs...>

## House patterns
- Errors: ...
- Logging/observability: ...
- Config/secrets: ...
- Architecture: <layering, ports/adapters, module boundaries>
- Preferred libraries for: <http, db, validation, testing...>

## Non-goals
- ...

## Decisions
- See docs/decisions.md (<count> entries)
```

The "Explicitly NOT constraints" section matters: it's where phantom constraints go to die.

## 4. Close

Show a summary of what was discovered versus what the user supplied, and point to the likely next command (`/keystone:shape` for new work, `/keystone:critique` for existing code).
