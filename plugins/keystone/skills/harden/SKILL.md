---
name: harden
description: "Bring existing code up to the production bar: explicit contracts, failure handling, timeouts and bounds, idempotency, tests that catch real bugs, observability and security fixes, verified by running them. Edits code. Invoke with /keystone:harden <file, module, or directory>."
disable-model-invocation: true
argument-hint: "<target path or module>"
---

# /keystone:harden

This is the "lock it down" pass, for code whose functionality the user is happy with. It's where tests belong.

Target: $ARGUMENTS

Load `production-bar` (read `${CLAUDE_PLUGIN_ROOT}/skills/production-bar/references/checklist.md`) and `engineering-taste`.

## Steps

1. **Baseline.** Read the target, its callers, its tests, `ENGINEERING.md` and house patterns. Run the existing tests and record the result so you can't break things unknowingly. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/slop_scan.py" <paths>`.
2. **Gap list.** Walk the production-bar pass against the target. Produce a ranked list (P0-P3) of gaps. If a recent `/keystone:critique` or `/keystone:redteam` exists in the conversation, start from its findings.
3. **Confirm scope.** Show the list and what you plan to fix. Default: all P0 and P1. Ask before changing public interfaces, adding dependencies, or making behavior changes callers might notice.
4. **Fix with established tools.** Use the project's existing libraries and patterns first; adopt a maintained library (via `prior-art`) rather than hand-writing retries, validation, rate limiting or similar. Typical work:
   - Explicit contracts: types, schemas, validation at trust boundaries.
   - Specific error handling with context; no swallowed errors.
   - Timeouts, size limits, pagination, streaming, backpressure.
   - Retries with backoff and jitter, only around idempotent operations; idempotency keys where needed.
   - Structured logging, metrics hooks, health checks, following house conventions.
   - Security fixes: parameterization, secret handling, verification re-enabled.
5. **Tests that bite.** For every fix, add a test that fails without it (write the failing test first where practical). Add edge-case and failure-injection tests; property-based tests for invariants.
6. **Verify.** Run the full relevant test suite, linters and type checks. Re-run the scanner. Fix what you broke.
7. **Report** in production-bar's honest-completion format: what was fixed (by severity, with locations), the tests added, verification commands and results, what's left and why.

Keep diffs focused: hardening is not a rewrite. If the structure itself is the problem, stop and recommend `/keystone:deepen`.
