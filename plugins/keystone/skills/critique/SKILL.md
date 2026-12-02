---
name: critique
description: "Scored, evidence-based engineering review of existing code or a design document on eight dimensions, with findings ranked by severity and concrete fixes. Read-only. Invoke with /keystone:critique <file, directory, module, or design doc>."
disable-model-invocation: true
argument-hint: "<target path or module>"
---

# /keystone:critique

Target: $ARGUMENTS

Load `engineering-taste` (read `${CLAUDE_PLUGIN_ROOT}/skills/engineering-taste/references/slop-catalog.md`) and `production-bar`. This command **does not edit files**.

## Steps

1. **Scope.** Resolve the target to concrete files. If it's huge, critique the core and say what was sampled. Read `ENGINEERING.md` and the decision log so you judge against the project's actual bar, not a generic one.
2. **Mechanical scan.** Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/slop_scan.py" <paths> --format json`. Treat results as leads; confirm each before reporting.
3. **Understand before judging.** Trace the main flows. Identify the problem class of each major piece (`framing`), and whether a canonical primitive or library exists that it reimplements.
4. **Score each dimension 0-4** (0 absent/broken, 1 poor, 2 acceptable for a prototype, 3 production-grade, 4 exemplary), each with one line of evidence:
   1. **Problem fit**: right primitives and libraries; no reinvented wheels.
   2. **Architecture**: seams, deep modules, dependency direction, named patterns, no speculative abstraction.
   3. **Correctness**: contracts, invariants, edge cases.
   4. **Failure handling**: errors, timeouts, retries, idempotency, bounds.
   5. **Performance and efficiency**: data structures vs. operation profile, accidental quadratics, streaming vs. loading, caching lifecycle, work placement (inline vs. queued), toolchain configuration.
   6. **Verification**: proportionate to maturity. Prototype: can its behavior be checked quickly? Settled code: tests that bite, with edges and failures covered.
   7. **Operability and security**: logging, config, secrets, input validation.
   8. **Evolvability and clarity**: naming, cohesion, public surface, docs.
5. **Findings.** Each one has: severity (P0-P3), location (`file:line`), what's wrong, why it matters (concrete failure scenario), and the fix (naming the library/pattern when relevant). Rank P0 first. Merge duplicates. No style nitpicks unless they hide a bug.
6. **What's good.** Two or three things to keep, so fixes don't destroy them.

## Output

```
Critique: <target>   Overall: <sum>/32   Bar from ENGINEERING.md: <level>

| Dimension | Score | Evidence |
...

Findings
P0  path:line — <issue>. Fails when <scenario>. Fix: <fix>.
...
Keep: ...
Next: /keystone:harden <target> | /keystone:deepen <target> | /keystone:redteam <target>
```

Recommend `harden` for failure, bounds, tests and security findings, and `deepen` for structure and reinvented wheels.
