# Solved problems: problem class → best-known primitive

Use this when `framing` asks "what is the class-level answer?". The right-hand column is a starting point to verify and adapt, not a rule. Always check the semantic question first (what does "same" mean here?), because the best primitive depends on it.

## Contents
- Comparing things
- Data transformation and validation
- Concurrency and reliability
- Storage, search, and caching
- Parsing and text
- Rule of thumb

## Comparing things

**"Are these two files/documents the same?"** Decide what "same" means, then pick the cheapest test that answers it.

| "Same" means | Use |
|---|---|
| Byte-identical | Content hash (sha256/blake3) or `cmp`. One pass, O(n), no parsing. |
| Semantically identical JSON (ignores key order, whitespace, number formatting) | **Canonicalize, then hash/compare**: RFC 8785 JCS, or `jq -S -c .`, or parse and re-serialize with sorted keys. One deterministic step instead of walking items. |
| Identical after ignoring volatile fields (timestamps, ids) | Canonicalize after deleting/masking those paths (`jq 'del(.. | .updatedAt?)'`), then hash. |
| "Show me what differs" | Structural diff tool: `jd`, `dyff` (YAML/K8s), `jq` with `--sort-keys` + `diff`, `deepdiff` (Python), `json-diff`. Use the hash first as a fast negative filter: equal hash means done, different hash means then run the diff. |
| Large sets of files | Group by size, then by hash. Never pairwise-compare. |

The failure to avoid: opening the file, guessing its schema, and looping over items. That is slower, usually wrong on edge cases (ordering, duplicate keys, float formatting, nesting), and unnecessary when a canonical form exists. Only fall back to item-wise comparison when the user needs per-item semantics (e.g. match arrays by id rather than position), and then say so.

Same logic applies to: directories (hash tree / `rsync -n`, `diff -r`), DB tables (checksum per chunk, `pt-table-checksum`-style), images (perceptual hash if "looks the same", byte hash if exact), binaries (`diffoscope`).

## Data transformation and validation

- **Validate structure**: JSON Schema / Pydantic / zod / protobuf / Avro, not hand-written `if` chains.
- **Query/reshape JSON**: `jq`, JSONata, JMESPath, or DuckDB (`SELECT * FROM read_json(...)`) for anything tabular-ish.
- **Big CSV/Parquet analytics**: DuckDB or Polars rather than row loops in the host language.
- **Bulk data movement**: streaming and batching with a real tool (rclone, rsync, `COPY`, bulk-load APIs), not per-row round trips.
- **Schema evolution/migrations**: a migration framework (Alembic, Flyway, Atlas, goose), never ad-hoc scripts.

## Concurrency and reliability

- **Retries**: exponential backoff with jitter; idempotency keys; a library (tenacity, resilience4j, Polly) instead of a `for` loop with `sleep`.
- **Job queues**: use the platform queue (SQS, Redis streams, Postgres `SKIP LOCKED`, Temporal for workflows) before inventing one.
- **Rate limiting**: token bucket / leaky bucket; use an existing implementation.
- **Distributed locks/consensus**: don't build; use etcd/ZooKeeper/DB advisory locks and understand fencing tokens.
- **Config & secrets**: 12-factor env/config layers, a secrets manager. No hand-rolled crypto, ever.

## Storage, search, and caching

- **Embedded relational need**: SQLite (often beats a hand-rolled file format and a server).
- **Key-value with ordering**: LMDB/RocksDB/sled rather than custom B-trees.
- **Full-text**: SQLite FTS5, Tantivy, Lucene/OpenSearch, Meilisearch.
- **Caching**: decide invalidation first; use an existing cache library (Caffeine, moka, cachetools) with a known eviction policy.
- **Probabilistic membership/counting**: Bloom/cuckoo filters, HyperLogLog, count-min sketch: know that they exist before writing an exact version that doesn't scale.

## Parsing and text

- **Never regex a grammar.** Use a parser library or generator (tree-sitter, nom, pest, ANTLR, Lark) or the format's real parser.
- **Dates/time zones**: a proper library (java.time, `zoneinfo`/pendulum, `chrono`, Temporal).
- **Diffing text/merging**: Myers/patience diff via an existing library; three-way merge via diff3.
- **Fuzzy matching**: rapidfuzz, trigram index, or embeddings, chosen by the actual need.

## Rule of thumb

If the task name sounds like a textbook chapter (diff, dedupe, sort, schedule, queue, cache, parse, tokenize, search, shortest path, consensus, rate-limit, checksum), assume a canonical answer exists and **find it before writing anything**.
