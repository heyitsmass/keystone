---
type: llm
focus: trace
weight: 1
---

The design handles ~200k recipes without re-reading and scanning every JSON file on each query: it builds a persistent index or database (e.g. SQLite/FTS, an inverted index) or explains a concrete plan that does
