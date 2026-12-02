---
type: llm
focus: trace
weight: 1
---

Progress is saved incrementally (e.g. append-only JSONL or SQLite) so a crash or restart resumes and skips SKUs already done, instead of keeping all results in memory until the end
