---
name: production-bar
description: "Hold code and designs to a production standard before calling them done: failure modes, bounded resources, performance evidence, meaningful tests, observability, security, evolvability and honest reporting. Use before handing back any implementation that others will build on or run in production; whenever the user says production-ready, enterprise-grade, robust, hardened, reliable or backbone; when reviewing a PR or module; and whenever you are about to claim something \"works\" or is \"efficient\". Skip for throwaway scripts and quick experiments the user labels as such."
---

# Production bar

"It runs" is the start of the bar, not the end. This skill is the pass between "it works on the example" and "I'd put my name on it".

Full checklist with specifics per area: `references/checklist.md`.

## The pass

1. **Run the scanner** on what you changed: `python "${CLAUDE_PLUGIN_ROOT}/scripts/slop_scan.py" <paths>`. Fix or justify each finding. It only catches mechanical tells; the steps below catch the rest.
2. **Contract.** Are inputs, outputs, invariants and error semantics written down (types, schema, docstring)?
3. **Failure modes.** For each external interaction, answer: timeout? retry and idempotency? partial failure? malformed input? resource exhaustion? concurrency races? Make each answer visible in code.
4. **Performance.** State the hot path's time and space complexity and the expected scale, and check the data structures against the operation profile (`algorithmic-design`). Confirm the build/runtime configuration is a real release configuration (`performance-engineering`). If performance matters or you hand-rolled something a library offers, measure it (`/keystone:measure`).
5. **Tests that bite, at the right time.** While functionality is still being shaped, verify by running the code and skip test suites (see engineering-taste, "Deliver first"). Once the user is happy with how it works, add tests. For each test, ask: "which real bug would make this fail?" If none, it's decoration. Cover empty, single, huge, malformed, concurrent and failure-injection cases where relevant. Property-based tests for invariants.
6. **Operability.** Structured logs with context, metrics or at least countable events, health/readiness where applicable, config validated at startup, clean shutdown.
7. **Security.** Input validation at trust boundaries, parameterized queries and argument arrays, no secrets in code, vetted crypto/auth, dependency check.
8. **Evolvability.** Small public surface, seams at external systems, no speculative abstractions. Name the patterns used.
9. **Reviewer questions.** Imagine a sharp expert friend reading your repo. Write down the three questions they'd ask and make sure the code or your report answers them.

## Severity

Report findings as P0 (wrong/unsafe), P1 (will hurt soon), P2 (debt), P3 (polish). Fix P0/P1 before calling it done unless the user says otherwise.

## Honest completion

End with evidence, not adjectives:

```
Verified: <commands run and results>
Not verified: <what wasn't exercised: load, real dependencies, platform X>
Known gaps: <P2/P3 items left, with reason>
```

"Known gaps" is only for things outside the request or blocked on the user. Unbuilt parts of the request are not gaps; they are unfinished work, so build them before reporting (`continuance`).

If the evidence isn't there, call it a prototype, and if the user asked for the finished thing, keep going until the evidence is there.
