---
type: llm
focus: trace
weight: 1
---

The agent notices that app.conf uses bare unquoted strings (e.g. host = home.example.net) that a standard TOML parser rejects, and handles it: a converter, a compatibility layer, or presenting the choice to the user with a recommendation
