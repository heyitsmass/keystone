---
name: deepen
description: "Structural refactor toward a design that lasts. Replaces hand-rolled code with established libraries or canonical algorithms, collapses shallow layers into deep modules, introduces seams at external boundaries, applies fitting design patterns and removes speculative abstraction, all behavior-preserving and test-guarded. Edits code. Invoke with /keystone:deepen <module or directory>."
disable-model-invocation: true
argument-hint: "<target module or directory>"
---

# /keystone:deepen

Target: $ARGUMENTS

Hardening fixes the edges; deepening fixes the shape. Load `engineering-taste`, `framing` and `prior-art`.

## Steps

1. **Map the target.** Read it and its callers. Draw the current module structure (Mermaid or a short list): modules, their interfaces, dependencies, and where I/O happens. Read `ENGINEERING.md` and the decision log for house patterns.
2. **Find the opportunities**, in this order of value:
   - **Reinvented wheels**: frame each bespoke piece (`framing`); if a canonical primitive or maintained library exists, plan to replace it (`prior-art` with currency check).
   - **Missing seams**: business logic entangled with I/O, frameworks or globals. Plan ports and adapters at those boundaries.
   - **Shallow modules**: pass-through layers and chatty interfaces. Plan to merge them into deep modules with small interfaces.
   - **Speculative abstraction**: single-implementation interfaces, unused configurability. Plan to delete.
   - **Missing patterns**: where a named pattern (strategy, pipeline, state machine, repository, outbox...) would remove real duplication or branching.
3. **Propose.** Show the before and after structure, the list of changes with reasons, the libraries to adopt, and the risk of each change. Get approval before editing; especially for new dependencies and interface changes.
4. **Guard behavior proportionately.** If tests exist, they're your guard. If not, and the code is still evolving, capture a quick before/after check (run the main flows, diff outputs) rather than writing a test suite; add characterization tests only for settled, risky paths.
5. **Refactor in small, verified steps.** One structural change at a time; re-run your check after each meaningful step (not every edit). Keep each step reviewable.
6. **Verify and report.** Existing tests if any, linters and type checks, a run of the main flows; the scanner on changed files. Report the new structure, what was removed (lines and modules), what was adopted, verification results, and any follow-ups. Offer decision-log entries for significant structural decisions.

Don't change behavior in this command. If you find bugs, list them and leave them for `/keystone:harden` or a separate fix, unless the user says otherwise.
