# Serialization formats

Verify current library versions and language support with `prior-art` before adopting.

## Contents
- Selection table
- Schema evolution rules
- When JSON is the right answer
- Practical notes

## Selection table

| Need | Format | Notes |
|---|---|---|
| Internal RPC between services, typed contracts | **Protocol Buffers** + gRPC (or Connect) | Compact, fast, codegen in most languages, clear evolution rules |
| Events on Kafka/streams with central schema governance | **Avro** + schema registry (or Protobuf + registry) | Writer/reader schema resolution; compatibility checks in CI |
| Zero-copy reads, mmap, hot loops, games | **FlatBuffers**, **Cap'n Proto** | Read fields without deserializing; larger than protobuf sometimes |
| Columnar analytics, data lakes | **Parquet** on disk, **Arrow** in memory / Flight on the wire | Compression + predicate pushdown; interop with DuckDB, Polars, Spark |
| Schemaless but compact JSON replacement | **MessagePack**, **CBOR** | Drop-in-ish; no schema evolution guarantees |
| Public web APIs, configs, human debugging | **JSON** (with JSON Schema/OpenAPI) | Readable, universal; slower and larger |
| Rust-only, fast internal | bincode / postcard / rkyv (zero-copy) | Language-locked; version carefully |
| Large binary blobs | Raw bytes + metadata header, or object storage + reference | Don't base64 large binaries into JSON |

Rough expectations (verify with your data): protobuf payloads are typically several times smaller than equivalent JSON and much faster to encode/decode; columnar formats compress tabular data dramatically and let readers skip columns.

## Schema evolution rules

- **Protobuf**: never change or reuse a field number; add new fields as optional; mark removed fields `reserved`; don't change field types except compatible ones; prefer `enum` with an `UNSPECIFIED = 0`.
- **Avro**: give new fields defaults; enforce BACKWARD/FORWARD/FULL compatibility in the registry; test with `buf breaking` / registry compatibility checks in CI.
- **All**: version the contract, not the endpoint path, where possible; keep schemas in one repo/module and generate code from them; run breaking-change checks in CI (`buf breaking`).

## When JSON is the right answer

Low volume, external/public consumers, browser clients without codegen, configs, debugging tools. Even then: stream large JSON (NDJSON for many records), validate with a schema at the boundary, use fast libraries (orjson, simdjson, System.Text.Json source generators, serde_json), and compress over the wire.

## Practical notes

- Measure encode/decode time and payload size on real data before switching; the win is largest for high-volume, numeric-heavy, nested data.
- gRPC brings HTTP/2 streaming, deadlines and codegen; consider Connect/gRPC-Web for browser clients.
- Keep timestamps and money in proper types (`google.protobuf.Timestamp`, integer minor units/decimal types), not strings or floats.
- Compression: zstd for general use (with dictionaries for many small similar messages), gzip/brotli for HTTP clients.
