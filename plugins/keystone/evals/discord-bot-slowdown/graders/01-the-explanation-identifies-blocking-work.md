---
type: llm
focus: trace
weight: 1
---

The explanation identifies blocking work on the asyncio event loop as the core cause (at least the per-message read+rewrite of stats.json and the synchronous requests call)
