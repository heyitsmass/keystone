---
name: measure
description: "Replace performance adjectives with evidence. Analyzes the complexity of hot paths, writes reproducible benchmarks comparing the current implementation against the naive version and established library alternatives, and reports numbers with methodology. Invoke with /keystone:measure <function, module, or operation>."
disable-model-invocation: true
argument-hint: "<code path or operation>"
---

# /keystone:measure

Target: $ARGUMENTS

"Efficient" is a claim. This command makes it a number.

## Steps

1. **Locate the hot path.** Read the target. Identify the operations that matter and their inputs. State expected scale from `ENGINEERING.md`, the user, or a sensible stated assumption.
2. **Analyze.** Time and space complexity of each hot operation, with the reasoning. Flag accidental quadratics, repeated allocations, N+1 I/O, sync I/O on hot paths, and lock contention.
3. **Choose comparators.** At minimum: the current implementation, and the best established alternative (library or canonical algorithm; use `prior-art` to find it). Add the naive version if the current one claims to be an optimization.
4. **Benchmark properly** with the ecosystem's real harness, not hand-rolled timing loops: `pytest-benchmark`/`pyperf`, `criterion`, Go `testing.B`, BenchmarkDotNet, JMH, `vitest bench`/`tinybench`, Google Benchmark. Requirements:
   - Several input sizes spanning realistic to 10× realistic, so scaling is visible.
   - Warm-up, multiple iterations, and reported variance.
   - Realistic data shapes (generated deterministically with a seed), including worst cases.
   - Correctness check: all comparators produce the same result on the same inputs.
   - Memory measured where it matters.
5. **Run it** and capture the output. Record machine and runtime versions.
6. **Interpret.** Does measured scaling match the complexity analysis? Where's the crossover between alternatives? Is the difference meaningful at the project's real scale?
7. **Recommend**: keep, replace with X, or optimize Y, with the expected gain. Don't optimize anything the numbers don't justify.

## Output

```
Measure: <target>
Complexity: <op> O(...) time, O(...) space — because ...
Setup: <harness, machine, runtime, sizes, seed>

| Impl | n=1e3 | n=1e4 | n=1e5 | memory | notes |
...
Findings: ...
Recommendation: ...
Reproduce: <exact command>
```

Commit the benchmark into the project (e.g. `benches/` or `tests/perf/`, matching conventions) only if the user agrees, so it can catch regressions later.
