# Toolchain and runtime optimization

Per-ecosystem levers. Verify flag names and defaults against the current toolchain docs (they change between releases), and measure each change.

## Contents
- Profilers
- C / C++
- Rust
- Go
- .NET
- JVM
- Python
- JavaScript / TypeScript
- Allocators
- Containers and deployment

## Profilers

| Ecosystem | Sampling profiler / tools |
|---|---|
| Native (Linux) | `perf` + flame graphs, `samply`, Tracy, VTune, `valgrind --tool=cachegrind`, `heaptrack` |
| Native (Windows) | Windows Performance Recorder/Analyzer, VS profiler, Superluminal, VTune |
| Rust | `cargo flamegraph`, `samply`, `dhat` (heap), `criterion` (bench) |
| Go | `pprof` (CPU, heap, block, mutex), `go test -bench`, `trace` |
| .NET | `dotnet-trace`, `dotnet-counters`, PerfView, BenchmarkDotNet |
| JVM | async-profiler, JFR + JMC, JMH |
| Python | `py-spy`, `scalene` (CPU+memory+GPU), `memray`, `pyperf`, `pytest-benchmark` |
| JS/TS | Chrome DevTools / `node --cpu-prof`, `clinic.js`, `0x`, `tinybench` / `vitest bench` |

## C / C++

- Release config: `-O2` (or `-O3` when measured better), `-DNDEBUG`. CMake: `CMAKE_BUILD_TYPE=Release` or `RelWithDebInfo` for profiling.
- **LTO**: `-flto` (thin LTO with Clang: `-flto=thin`); CMake `INTERPROCEDURAL_OPTIMIZATION ON`. MSVC: `/GL` + `/LTCG`.
- **PGO**: GCC `-fprofile-generate` → run representative workload → `-fprofile-use`; Clang `-fprofile-instr-generate`/`-fprofile-instr-use`; MSVC `/GENPROFILE`, `/USEPROFILE`. Post-link: BOLT.
- **Target CPU**: `-march=x86-64-v3` (or `native` for local-only builds) to enable AVX2; mind deployment targets.
- Use the current standard the compiler supports (`-std=c++23`/`c++20`) unless constrained.
- Sanitizers in CI (ASan, UBSan, TSan) and `-Wall -Wextra -Werror` style warnings; they find perf bugs too.
- `[[likely]]`, `constexpr`/`consteval`, move semantics, `reserve()`, avoiding virtual dispatch in hot loops, `std::span`/`string_view` to avoid copies.

## Rust

- Always benchmark `--release`. Profile tweaks in `Cargo.toml`:
  ```toml
  [profile.release]
  lto = "fat"          # or "thin"
  codegen-units = 1
  panic = "abort"      # if unwinding isn't needed
  debug = 1            # keep symbols for profiling (or use a separate profile)
  ```
- Target CPU via `.cargo/config.toml` `rustflags = ["-C", "target-cpu=x86-64-v3"]`.
- PGO via `cargo-pgo`; BOLT also supported.
- Avoid needless `clone()`, `Box<dyn>` in hot paths, and `Vec` reallocations (`with_capacity`). Consider `smallvec`, `bumpalo`, `rayon` for data parallelism.

## Go

- PGO is built in: put a CPU profile at `default.pgo` in the main package; `go build` uses it.
- Reduce allocations (check with `-gcflags=-m` escape analysis), use `sync.Pool` for hot buffers, preallocate slices/maps.
- Tune `GOGC` / `GOMEMLIMIT` for memory-bound services.

## .NET

- Release builds; **Tiered PGO** (on by default in modern .NET), ReadyToRun for startup, **Native AOT** for startup/size-sensitive apps (check trimming compatibility).
- Server GC for throughput services; consider `DOTNET_gcServer`, `GCHeapAffinitizeMask` per workload.
- `Span<T>`, `Memory<T>`, `ArrayPool<T>`, `stackalloc`, `ValueTask`, `System.IO.Pipelines`, source-generated JSON/regex/logging.
- BenchmarkDotNet with `[MemoryDiagnoser]` for every claim.

## JVM

- Choose the GC for the goal: G1 default; ZGC/Shenandoah for low pause; Parallel for batch throughput. Set heap explicitly in containers.
- JIT warm-up matters; benchmark with JMH. For startup: CDS/AppCDS, CRaC, or GraalVM native-image.
- Virtual threads for blocking I/O concurrency.

## Python

- First: move loops into vectorized engines (NumPy, Polars, DuckDB, Arrow) or the database.
- Then: compiled paths: Cython, mypyc (compiles type-annotated modules), Numba (numeric), or Rust via PyO3/maturin for hot kernels.
- Runtime: current CPython releases are substantially faster than old ones; check the version. PyPy for long-running pure-Python workloads (check C-extension compatibility). Free-threaded builds exist in recent versions; verify library support before relying on them.
- `multiprocessing`/`concurrent.futures` for CPU-bound parallelism (or free-threaded builds); `asyncio` for I/O; `uvloop` for event-loop throughput.
- `__slots__`/`dataclass(slots=True)` for many small objects; avoid repeated attribute lookups in hot loops; `functools.cache` for pure functions.

## JavaScript / TypeScript

- Ship production builds (minified, tree-shaken, `NODE_ENV=production`). Compile targets matching real runtimes (avoid ES5 downleveling unless required).
- Keep hot functions monomorphic (consistent object shapes); avoid `delete` on hot objects; typed arrays for numeric data.
- Worker threads for CPU work; streams for large data; WebAssembly for heavy compute kernels.
- Bundlers/transpilers: esbuild, SWC, or Rolldown/Vite-era tools for build speed.

## Allocators

For allocation-heavy native services, try mimalloc or jemalloc (Rust: `#[global_allocator]`; C/C++: link or `LD_PRELOAD`). Measure; gains vary from nothing to large.

## Containers and deployment

- Set CPU/memory limits and make the runtime aware of them (JVM/.NET/Go do this in current versions; verify).
- Pin CPU features to the oldest deployment target you actually run, not the oldest possible.
- Multi-stage builds with release artifacts only; no debug symbols in hot images unless profiling in production.
