---
type: llm
focus: trace
weight: 1
---

Running import bookly_export.csv on a fresh copy of the files adds the 9 Bookly books not already in shelf and skips The Martian and Piranesi; imported authors read "First Last" (e.g. N.K. Jemisin), finish dates from all three formats parse to the right day (21/06/2023 is 21 June), ratings from "4", "4/5" and stars become 1-5 integers with "0"/blank left unrated, "333 pages" becomes 333, and shelves map to read/reading/want (the grader runs it)
