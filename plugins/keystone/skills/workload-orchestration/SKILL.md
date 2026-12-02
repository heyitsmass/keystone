---
name: workload-orchestration
description: "Decide where, when and how each piece of work runs. Classify work by latency budget (request path, near-real-time, deferred, batch, precomputed), move everything that can wait off the critical path into queues, prefer queue-fed worker pools and pipelines over ad-hoc threads, choose the concurrency model (async I/O, thread pool, process pool, actors, distributed workers) from the work's nature, and prioritize, bound and back-pressure the flow. Use whenever code does slow or heavy work (I/O, mapping/transformation, enrichment, image/video/document processing, notifications, reports, sync with external systems), spawns threads or tasks, handles bursts, or mixes user-facing and background work; whenever you are about to write `Thread(...)` in a loop or `asyncio.gather` over an unbounded list; and in any service or pipeline design."
---

# Workload orchestration

The default model reflex is "make it parallel": spawn a thread per item, or `gather` everything at once. That produces unbounded concurrency, no priorities, no retries, and user-facing latency that depends on the slowest background task. Good systems instead ask of every unit of work: **how soon is it actually needed, and by whom?** Then they put it in the right lane.

Read `references/concurrency-models.md` for concurrency-model selection, queue patterns, prioritization schemes and pipeline shapes.

## 1. Classify the work by latency budget

| Lane | Budget | Examples | Where it runs |
|---|---|---|---|
| Critical path | ms, user is waiting | validate, authorize, the one write that must commit | inline, minimal |
| Near-real-time | seconds | send confirmation email, update search index, fan-out notifications | queue + workers, high priority |
| Deferred | minutes-hours | mapping/enrichment, thumbnails, recomputing aggregates, syncing to partners | queue + workers, normal/low priority |
| Batch | scheduled | reports, reconciliation, large reprocessing | scheduled jobs over partitions/chunks |
| Precomputed | before anyone asks | materialized views, denormalized read models, caches warmed at write time | at write time or build time |

The rule: **the critical path does only what the response depends on.** Everything else is recorded (ideally in the same transaction, via an outbox) and processed elsewhere. Then ask the inverse question too: can expensive read-time work move to write time (precompute) so reads are cheap?

## 2. Prefer queues and pools over raw threads

- Producer → **bounded queue** → **fixed-size worker pool** → results/next stage. This gives backpressure, retry points, observability (queue depth = lag), and a natural place for priorities.
- In-process: `queue.Queue(maxsize)` + `ThreadPoolExecutor`/`ProcessPoolExecutor`, `asyncio.Queue(maxsize)` + N consumer tasks, `Channel<T>` bounded, Go buffered channels + worker goroutines, Rust `tokio::sync::mpsc`/crossbeam channels, Java `ExecutorService` / virtual threads with a semaphore.
- Cross-process / durable: a job queue or broker (`prior-art`: Postgres-backed queues, Redis streams, SQS, RabbitMQ, Kafka for ordered logs, Temporal for long workflows).
- Never one thread/task per item for unbounded inputs. Bound concurrency with a pool size or semaphore derived from the bottleneck (CPU cores for CPU work; downstream rate limit or connection pool for I/O work).

## 3. Pick the concurrency model from the work's nature

| Work | Model |
|---|---|
| I/O-bound, many concurrent waits | async I/O (event loop) or virtual/green threads, bounded by a semaphore |
| CPU-bound | process pool / native threads without a GIL / data-parallel library (rayon, PLINQ, parallel streams, Polars) sized to cores |
| Mixed | separate pools per kind; never run CPU work on the event loop |
| Stateful entities with many messages | actors / single-owner workers keyed by entity (partitioned queues) |
| Multi-step, long-running, must survive crashes | durable workflow engine or job chain with persisted state |
| Ordered per key, parallel across keys | partition by key (Kafka partitions, consistent hashing to workers) |

## 4. Prioritize, bound and protect

- **Separate queues (or priority levels) per class of work** so a flood of low-value work can't starve high-value work; reserve capacity for the critical class.
- **Backpressure** at every boundary: bounded queues, rejecting or shedding load when full, rate limits toward dependencies.
- **Deadlines and timeouts** propagate with the work (cancellation tokens / `context.Context` / `asyncio.timeout`).
- **Idempotent handlers** because queues deliver at least once; retries with backoff and jitter; dead-letter after N attempts.
- **Batch where the downstream rewards it**: group writes, coalesce duplicate jobs, debounce bursts.
- **Observe**: queue depth, age of oldest item, throughput, failure rate per queue.

## Output

For a design: a table of work units with lane, trigger, queue/pool, concurrency bound, priority, retry policy. For code: bounded queues and pools instead of unbounded spawning, and a comment stating the bound and why.
