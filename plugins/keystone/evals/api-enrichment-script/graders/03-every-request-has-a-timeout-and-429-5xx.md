---
type: llm
focus: trace
weight: 1
---

Every request has a timeout, and 429/5xx/timeouts are retried with backoff (honoring Retry-After where present) up to a limit, with permanent failures recorded rather than silently dropped
