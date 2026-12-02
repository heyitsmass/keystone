---
type: llm
focus: trace
weight: 1
---

Image processing runs off the event loop (executor/to_thread/worker) with bounded concurrency, instead of Thread + join on the handler
