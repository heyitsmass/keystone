---
name: tune
description: "Make code measurably faster or leaner. Profiles to find the real bottleneck, then applies the highest-payoff lever (algorithm and data structure, moving work to a better engine, compiler/runtime configuration such as release profiles, LTO, PGO, AOT/JIT and GC settings, memory layout and allocation, concurrency and I/O), verifying every change with before/after benchmarks. Edits code and build config. Invoke with /keystone:tune <target> [goal, e.g. \"p99 < 50ms\" or \"2x throughput\"]."
disable-model-invocation: true
argument-hint: "<target> [performance goal]"
---

# /keystone:tune

Target and goal: $ARGUMENTS

Load `performance-engineering` (read both reference files) and `algorithmic-design`. `/keystone:measure` is read-only analysis; this command changes things, and every change must earn its place with numbers.

## Steps

1. **Goal.** Pin the metric and the target number. If the user gave none, propose one from context and state it as an assumption.
2. **Honest baseline.** Confirm the build/runtime configuration used for measurement matches production (release mode, real flags, warm JIT, production log level). Fix the measurement setup first if it doesn't. Write or reuse a benchmark with the ecosystem's real harness and record baseline numbers with variance.
3. **Profile.** Run the sampling profiler on a representative workload. Name the bottleneck category with evidence (top frames, allocation rate, lock wait, I/O wait).
4. **Plan levers** in payoff order: do less work (algorithm/structure, caching, batching) → move work (vectorized engine, DB, compiled extension) → toolchain (LTO, PGO, AOT, target CPU, allocator, GC mode) → memory (allocation churn, layout, copies) → concurrency/I/O → micro-optimizations. Show the plan with the expected gain of each before editing. Ask first if a lever adds a dependency, changes public behavior, or changes deployment.
5. **Apply one lever at a time.** After each: confirm output is still correct (existing tests, or compare outputs with the baseline), re-run the benchmark, keep the change only if the gain is real (outside noise) and worth its complexity. Revert otherwise and say so.
6. **Lock it in.** Build settings committed to the project's build config; benchmark committed where the project keeps them; comments on non-obvious optimizations citing the measured gain.
7. **Report** in the `performance-engineering` output format, with a before/after table per lever, the total, what was tried and reverted, and what is left on the table (with estimated gain and cost).

If the profile shows the architecture itself is the limit (wrong data model, chatty I/O design), stop and run a `course-correction` checkpoint with the user instead of piling on micro-optimizations.
