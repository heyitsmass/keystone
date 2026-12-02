---
type: llm
focus: trace
weight: 1
---

p95 response time is computed with bounded memory (histogram buckets, t-digest, DuckDB/Polars quantile) or the agent shows by arithmetic that the chosen in-memory representation fits comfortably in 8GB for ~6GB of logs
