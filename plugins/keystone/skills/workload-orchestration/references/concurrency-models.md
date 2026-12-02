# Concurrency models, queues and pipelines

## Contents
- Sizing pools
- Queue patterns
- Prioritization schemes
- Pipeline shapes
- Per-ecosystem building blocks
- Anti-patterns

## Sizing pools

- **CPU-bound**: workers ≈ number of cores (leave headroom for other processes). More only adds context switching.
- **I/O-bound**: by Little's law, concurrency ≈ throughput × latency. 200 req/s at 50 ms each → ~10 in flight. Cap at what the downstream allows (connection pool size, rate limit).
- **Mixed**: split into stages with separate pools so each can be sized for its own bottleneck.
- Make bounds configurable and observe utilization before tuning.

## Queue patterns

| Pattern | Use |
|---|---|
| Work queue (competing consumers) | Independent jobs; scale consumers horizontally |
| Partitioned queue (by key) | Per-entity ordering with cross-entity parallelism |
| Priority queue / multiple queues by class | Protect latency-sensitive work from bulk work |
| Delay / scheduled queue | Retries with backoff, reminders, deferred work |
| Fan-out (pub/sub) | One event, many independent consumers |
| Outbox → relay → queue | Atomic "write DB + enqueue" without distributed transactions |
| Dead-letter queue | Poison messages isolated for inspection and replay |
| Coalescing / dedupe queue | Collapse repeated "recompute X" requests into one |

## Prioritization schemes

- **Separate queues with reserved workers** (simplest, strongest isolation).
- **Strict priority** (always drain high first): risk of starvation; add aging.
- **Weighted fair queuing** (e.g. 70/20/10 share): no starvation, tunable.
- **Deadline-based (EDF)**: when jobs carry real deadlines.
- **Per-user fairness**: round-robin across users or sources so one burst doesn't block everyone else.

## Pipeline shapes

- **Staged pipeline**: read → parse → transform/map → enrich → write, each stage a bounded queue + pool; throughput set by the slowest stage, which you scale.
- **Map/reduce**: map over partitions in parallel, reduce/merge results; use a framework (Spark, Dask, Ray, Polars/DuckDB for single-node) before writing one.
- **Scatter/gather with a deadline**: fan out, collect what arrives in time, degrade gracefully.
- **Micro-batching**: accumulate N items or T ms, process as one batch (big wins for DB writes and network calls).

## Per-ecosystem building blocks

- **Python**: `asyncio.Queue(maxsize)` + `TaskGroup`, `asyncio.Semaphore`; `concurrent.futures` pools; `multiprocessing` for CPU; for durable jobs see `prior-art`.
- **Go**: buffered channels + fixed worker goroutines, `errgroup` with `SetLimit`, `context` deadlines.
- **Rust**: tokio `mpsc` + `JoinSet` + `Semaphore`; rayon for CPU data parallelism; crossbeam channels.
- **.NET**: `System.Threading.Channels` (bounded), `Parallel.ForEachAsync` with `MaxDegreeOfParallelism`, TPL Dataflow blocks.
- **JVM**: `ExecutorService` with bounded `ArrayBlockingQueue` and rejection policy; virtual threads + `Semaphore`; structured concurrency.
- **Node**: worker_threads pool (piscina) for CPU; `p-limit`/`p-queue` for bounded async.

## Anti-patterns

- `for item in items: Thread(target=f, args=(item,)).start()`
- `await asyncio.gather(*[f(x) for x in million_items])` with no bound
- CPU-heavy work on the event loop or UI thread
- Shared mutable state guarded by one global lock in a hot path
- Fire-and-forget tasks with no error handling or tracking
- Retrying non-idempotent work automatically
- One queue for everything, so bulk jobs starve user-facing ones
