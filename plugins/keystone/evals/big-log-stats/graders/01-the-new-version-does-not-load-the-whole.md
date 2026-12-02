---
type: llm
focus: trace
weight: 1
---

The new version does not load the whole file or all parsed rows into memory: it streams lines/chunks or uses an out-of-core engine (e.g. DuckDB, Polars streaming)
