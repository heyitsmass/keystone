---
type: llm
focus: trace
weight: 1
---

The script avoids moving files that are still being downloaded (e.g. ignores .crdownload/.part/.tmp and/or waits until the size stops changing or the file can be opened exclusively)
