---
name: data-efficiency
description: "Move, store and hold data efficiently. Stream instead of loading whole files or result sets into memory; reuse and share data instead of copying or recomputing it; pick compact, schema-evolvable serialization (Protocol Buffers, FlatBuffers, Cap'n Proto, Avro, MessagePack, Arrow/Parquet) where JSON is too slow or too large; and design caches with a full lifecycle (what, where, key, TTL, invalidation, stampede protection, bounds, warming, metrics). Use whenever code reads files, downloads, uploads, exports or imports data; handles large or unbounded datasets; defines APIs, messages, events or storage formats between services; adds a cache or memoization; or when memory use, payload size, bandwidth or serialization cost matters."
---

# Data efficiency

Three habits separate efficient systems from the default output: **data flows through instead of piling up** (streaming), **work is done once and shared** (reuse and caching with a real lifecycle), and **bytes on the wire and on disk are chosen deliberately** (serialization formats). Each is cheap to get right at design time and expensive to retrofit.

References:
- `references/memory-and-streaming.md`: streaming patterns per ecosystem, zero-copy, buffer reuse, interning, memory mapping, memory budgets.
- `references/serialization-formats.md`: format selection table, schema evolution rules, when JSON is fine.
- `references/caching-lifecycle.md`: the cache design checklist, invalidation strategies, stampede protection, tiering.

## 1. Stream by default

If the size of the input isn't bounded and small, process it as a stream: read in chunks, transform incrementally, write as you go. Memory stays flat regardless of input size, and the first output arrives sooner.

- Files: iterate lines/chunks; never `read()` / `readFileSync` / `ReadAllText` an unbounded file.
- HTTP: stream request and response bodies; upload/download with streaming APIs and multipart chunks.
- Databases: server-side cursors / `yield_per` / `fetchmany` / async iterators, `COPY` for bulk.
- Compose stages as generators/iterators/streams/pipes so data flows end to end (`algorithmic-design` for the per-item work, `workload-orchestration` when stages run concurrently).
- Use the right tool for big data: DuckDB/Polars/Arrow scan files lazily and out of core.

## 2. Reuse instead of recompute or copy

- **Compute once, use many times**: hoist invariant work out of loops; derive multiple outputs from one decode/parse/pass (one image decode → all thumbnail sizes; one parse → validation, indexing and storage).
- **Share, don't copy**: slices/views/spans/`memoryview`/`Bytes`/`ArrayPool`; pass references to immutable data; structural sharing for versions.
- **Intern and deduplicate** repeated values (strings, enum-like values, identical blobs by content hash).
- **Reuse buffers and objects** in hot paths (pools, `reserve`, arena allocation).
- **Content-address** derived artifacts (hash of inputs → output) so identical work is never redone and caches are trivially correct.

## 3. Choose the bytes deliberately

JSON is fine for human-facing, low-volume, loosely coupled APIs. For high-volume service-to-service traffic, events, storage and analytics, choose by need:
- **Protocol Buffers** (gRPC, typed contracts, compact, good evolution rules) as the default for internal RPC and events.
- **FlatBuffers / Cap'n Proto** when you need zero-copy reads (game state, mmap'd data, very hot paths).
- **Avro** with a schema registry for Kafka-style event streams.
- **MessagePack / CBOR** for schemaless but compact JSON replacement.
- **Arrow** (in memory / over the wire with Flight) and **Parquet** (on disk) for columnar analytics.
Whatever the format, define the schema, plan evolution (field numbers, optional fields, never reuse tags), and compress at the transport (zstd/gzip/brotli) when payloads are large.

## 4. Caches have lifecycles

A cache without an invalidation and bounds story is a bug waiting for scale. For every cache, write down: what is cached and why (measured miss cost), where (in-process, shared, CDN, client), the key, freshness (TTL with jitter, or event-driven invalidation), size bound and eviction policy, stampede protection (single-flight / request coalescing, stale-while-revalidate), negative caching, warming, and metrics (hit rate, evictions, staleness). Prefer caching immutable, content-addressed data, where invalidation disappears.

## Tells

- `read()` / `readlines()` / `ReadAllText` / `readFileSync` / `.json()` on unbounded inputs; `fetchall()` on big queries.
- Building a giant list only to iterate it once.
- Decoding/parsing the same input repeatedly for different outputs.
- JSON between high-volume internal services, or strings for numbers and timestamps.
- `@lru_cache` / memoize / dict caches with no bound, on methods (holds `self` forever), or on data that changes.
- Caches with no invalidation story, or TTLs all expiring at the same moment.

## Output

For a design: data-flow sketch showing where data streams, what is cached (with lifecycle), and which formats cross each boundary. For code: streaming APIs, bounded caches with explicit TTL/invalidation, and a short note on the memory profile (peak memory independent of input size, or the bound).
