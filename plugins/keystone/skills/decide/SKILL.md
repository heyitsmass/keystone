---
name: decide
description: "Make a consequential technical choice explicit. Gathers at least three options, builds an evidence-backed trade-off matrix, recommends one, and records it in the decision log (docs/decisions.md). Invoke with /keystone:decide <question>, e.g. \"Postgres queue vs SQS vs Temporal for job processing\"."
disable-model-invocation: true
argument-hint: "<decision to make>"
---

# /keystone:decide

Decision: $ARGUMENTS

Load `decision-records`. Load `framing` for the context, and `prior-art` for evidence.

## Steps

1. **Context.** Read `ENGINEERING.md`, the decision log (look for an entry this would supersede), and relevant code. State the forces: requirements, stated and discovered constraints, real expected scale, the user's time, skills and running-cost limits.
2. **Options.** At least three, including any the user named, one they didn't, and "defer / do nothing" when it's plausible. If the options are all variants of one idea, load `divergence` to widen them.
3. **Evidence.** For each option, gather facts that affect the criteria: docs, benchmarks, known limitations, maintenance status, cost. Cite sources; mark guesses.
4. **Matrix.** 4-6 criteria derived from the forces, weighted if the user has priorities. Show it.
5. **Recommend**, with the decisive reasons and the conditions under which you'd choose differently.
6. **Confirm and record.** Ask the user to accept, adjust or reject. On acceptance, add an entry to `docs/decisions.md` (or the repo's existing decision convention) in the `decision-records` format.
7. If `ENGINEERING.md` exists and the decision changes house patterns or constraints, offer to update it.
