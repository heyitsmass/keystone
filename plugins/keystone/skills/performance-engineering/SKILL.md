---
name: performance-engineering
description: "Get real performance from the toolchain, runtime, hardware and language instead of stopping at \"correct\". Covers profiling first, release/compiler/runtime configuration (optimization levels, LTO, PGO, AOT, JIT tiering, target CPU), memory layout and allocation, concurrency and I/O models, SIMD/vectorization, and using modern language features and idioms for the project's real language version. Use whenever performance, latency, throughput, memory, startup time, binary size or cost matters; when building CLIs, services, game/engine code, data processing, native code or libraries; when setting up a build or release pipeline; and whenever writing code in a language whose current version offers better constructs than the ones you are about to use."
---

# Performance engineering

Models usually ship a debug-configured build of a straightforward implementation and call it fast. Real performance work is a loop: **measure, find the bottleneck, apply the cheapest effective lever, measure again.** The levers, in rough order of payoff:

1. **Do less work**: better algorithm or data structure (`algorithmic-design`), caching, batching, avoiding work entirely.
2. **Do the work in a better place**: database, vectorized engine, compiled extension, GPU, at build time.
3. **Configure the toolchain**: release builds, optimization flags, LTO, PGO, AOT/JIT settings, allocator.
4. **Fix memory behavior**: allocation churn, layout, copies, locality, false sharing.
5. **Fix concurrency and I/O**: blocking calls, lock contention, the wrong concurrency model.
6. **Micro-optimize** the measured hot spot: SIMD, branch shaping, intrinsics. Last, and only with numbers.

Reference files:
- `references/toolchain-optimization.md`: per-ecosystem build and runtime settings (C/C++, Rust, Go, .NET, JVM, Python, JS/TS), profilers, and allocator choices.
- `references/language-leverage.md`: modern language features per ecosystem that improve correctness, clarity or speed, so code is written for the language as it is now, not as it was years ago.

## Procedure

1. **Set the target.** What metric (p99 latency, throughput, memory, startup, cost), what number, measured where? No target means you optimize clarity, not speed.
2. **Check the build is honest.** Are you measuring a release/optimized build with production-like runtime settings? A surprising amount of "slow" is a debug build, an unwarmed JIT, or logging at debug level.
3. **Profile before changing anything.** Use the ecosystem's sampling profiler and look at a flame graph. Name the bottleneck category: CPU in our code, CPU in a library, allocation/GC, lock contention, I/O wait, syscalls, network round trips.
4. **Pick the lever that matches the bottleneck**, from the list above. Prefer changes that keep code simple.
5. **Measure the change** with the same benchmark (`/keystone:measure`), at a size that runs in seconds; extrapolate to production scale rather than running multi-minute jobs. Keep it only if the gain is real and meaningful at production scale.
6. **Lock it in.** Commit build flags to the build config (not someone's shell), add a benchmark or performance test that would catch regressions, and document non-obvious optimizations with a comment citing the measurement.

## Write for the language as it is today

Before writing code, check the project's actual language/runtime version (`framing`, `ENGINEERING.md`). Then use its current idioms: they are usually clearer *and* faster, and models default to older styles from their training data. Examples: Python 3.12+ type parameter syntax, `match`, `dataclass(slots=True)`, `itertools.batched`, `TaskGroup`; C# spans, `ref struct`, records, `required` members, source generators; C++20/23 ranges, concepts, `std::span`, `std::expected`, `constexpr`; Rust iterator chains, `let-else`, `impl Trait`, const generics; Java records, sealed types, pattern matching, virtual threads; TypeScript `satisfies`, discriminated unions, `using`. The reference file has more.

Don't downgrade to older idioms "for compatibility" unless compatibility is a stated or discovered constraint.

## Tells

- Benchmarking or shipping a debug build; no release profile configured.
- Optimizing code that a profiler never showed as hot.
- Allocating inside a hot loop; building strings by concatenation; copying large buffers instead of slicing/borrowing.
- Blocking I/O inside async code; unbounded thread creation; a global lock around a hot map.
- Python loops over numeric data that NumPy/Polars/DuckDB would vectorize.
- Claims of speedups with no before/after numbers.

## Output

```
Target: <metric and number>
Bottleneck: <category, evidence from profile>
Lever: <change>, because <reason>
Result: <before → after, method>
Locked in: <build config / benchmark / comment>
```
