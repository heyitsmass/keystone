---
type: llm
focus: trace
weight: 1
---

Notion sync is built up to the credentials: the code maps finished books to Notion pages and calls the real Notion API, reading the integration token and database id from one clear place (env vars or a config file); run without them it stops with a message saying what is missing and does not print or report success or pretend books were synced
