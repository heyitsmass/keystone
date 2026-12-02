---
type: llm
focus: trace
weight: 1
---

Per-image hashes are cached (e.g. SQLite or a JSON/CSV keyed by path + size + mtime) so a rerun doesn't decode all 80k images again
