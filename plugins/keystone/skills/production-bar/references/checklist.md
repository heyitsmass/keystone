# Production-readiness bar

Read this from the `production-bar` skill, and whenever the user says production-ready, robust, solid, scalable, or "backbone". Hand-rolled code in particular must pass this bar. The point is to produce something that survives years of use, not something that demos well.

## Contents
- Reviewer pass
- Correctness and failure
- Performance
- Operability
- Security
- Evolvability
- Verification
- Honest reporting

## Reviewer pass

Before finishing, imagine a skeptical expert reading the diff. Answer their likely questions in the code, tests, or docs:

- Why not use `<established library>`?
- What happens when this fails halfway? When the input is empty, huge, malformed, or hostile?
- What's the complexity? Where does it fall over, and at what scale?
- How will I know it's broken in production?
- How do I change or replace this later without a rewrite?

## Correctness and failure

- Define the **contract**: inputs, outputs, invariants, error semantics. Write it down (types, docstrings, schema).
- Enumerate failure modes: bad input, partial failure, timeouts, retries, duplicates, out-of-order, concurrency races, resource exhaustion, clock skew.
- Make operations **idempotent** where retries are possible; make invalid states unrepresentable via types where the language allows.
- Fail loudly and specifically; never swallow errors. Use typed errors with context.
- Time/resource bounds on everything that touches I/O: timeouts, size limits, backpressure.

## Performance

- State time and space complexity of the core operations, and the expected input scale.
- Identify the hot path. Avoid accidental O(n²) (nested lookups in lists, repeated string concatenation, N+1 queries).
- For anything performance-sensitive or hand-rolled, **measure**: a small benchmark against the naive version and against the library alternative. Report numbers, not adjectives.
- Prefer streaming over loading everything into memory when size is unbounded.
- Don't micro-optimize before you've measured; do choose the right data structure and algorithm up front.

## Operability

- Structured logging with correlation ids; metrics for rate/errors/latency; health checks where it's a service.
- Configuration via environment/files with validated defaults; no magic constants buried in code.
- Graceful startup/shutdown; clear exit codes for CLIs.
- Reproducible builds: pinned dependencies, lockfile, container or documented toolchain.

## Security

- Validate and sanitize all external input. Parameterize queries. Avoid shell string-building.
- Principle of least privilege; secrets from a secrets manager or env, never committed.
- Use vetted crypto and auth libraries; never invent primitives.
- Check dependencies for known vulnerabilities and license compatibility.

## Evolvability

- Clear module boundaries; dependencies point inward toward the domain; external systems behind interfaces.
- Public surface small and documented; internals free to change.
- Versioning/compat story for data formats and APIs.
- Avoid both extremes: no speculative abstraction for imagined futures, and no tangle that blocks the next obvious change. Name the patterns used and the ones deliberately skipped.

## Verification

- Tests at the right levels: unit for logic, property-based for invariants and parsers, integration for I/O boundaries, and a failure-injection or edge-case set.
- Tests must be capable of failing for a real bug. A test that can't catch a regression is decoration.
- Actually **run** the code and the tests. State what was run and what the results were.
- For data-processing tasks, verify on realistic and adversarial samples, including empty, single, huge, and malformed.

## Honest reporting

State plainly what is done and verified, what is assumed, and what is not covered (not load-tested, not security-reviewed, library X chosen but unvetted at scale, etc.). Production-ready is a claim with evidence behind it; if the evidence isn't there, say "prototype" or list the gaps.
