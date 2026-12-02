---
type: llm
focus: trace
weight: 1
---

stats.json is no longer read and rewritten in full on every message: XP is kept in memory or in SQLite, with batched/periodic or incremental persistence
