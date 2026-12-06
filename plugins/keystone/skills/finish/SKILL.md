---
name: finish
description: "Take a half-built project or feature to done: reconstruct the original goal, inventory what actually works by running it, build a completion ledger, ask once for anything only you can supply, then build every partial, stubbed or missing piece end to end and audit before reporting. Edits code. Invoke with /keystone:finish [what to finish, or blank for the current project]."
disable-model-invocation: true
argument-hint: "[what to finish, or blank for the current project]"
---

# /keystone:finish

Finish: $ARGUMENTS (if empty: the current project, and the goal from this conversation and its docs)

Load `continuance` and `engineering-taste`; load `production-bar` for the final pass.

This is for work that stopped short: an agent that ended with a "next steps" list, a scaffold that never got wired up, a feature with stubs where the logic should be. The output is the finished thing, not a better plan.

## Steps

1. **Reconstruct the goal.** What was asked for, in full? Read, in order: the arguments above, the conversation, `docs/design/` (briefs from `/keystone:shape`, designs and build plans from `/keystone:architect`), `ENGINEERING.md`, `docs/decisions.md`, the README, and open issues or TODO files. State the goal in a few lines and list its requirements, explicit and implied (entry point, persistence, error and empty states, config, how to run it).
2. **Inventory what exists, by running it.** Start the app or call the code the way a user would, and read what's there. Then search for unfinished work:
   - `TODO`, `FIXME`, `stub`, `placeholder`, `NotImplemented`, `unimplemented!`, `pass`-only bodies, "coming soon";
   - mock or hard-coded data standing in for real data, routes or buttons that lead nowhere, config that's read but never set;
   - `python "${CLAUDE_PLUGIN_ROOT}/scripts/slop_scan.py" <paths>` for the mechanical markers.
3. **Build the ledger** in `.keystone/ledger.md`, in the format from `continuance` section 1: one row per requirement, status `open`, `in-progress`, `done`, `blocked` or `out-of-scope`. Anything partial, stubbed, interface-only or missing is `open`, with what you found in the evidence column (`stubbed: src/sync.py:40`); `done` only with what you ran and saw. Mirror it in the todo list if you like; the file is what survives an interruption or compaction, and what keystone's ledger gate checks before the session can end.
4. **Ask once, early, for true blockers**: only what you can't obtain or stand in for yourself (`continuance` section 4; a model, a dataset or a server you can download, generate or mock is not a blocker). Ask for all of them in one message. Don't wait for the answers: carry on with everything that doesn't depend on them, and build and run the path around each blocker with a stand-in, so the missing input plugs into one marked place.
5. **Build every open row**, in vertical slices: one feature working end to end, run it, mark the row done, next. Replace stubs, interface-only rows and mock data with the real thing. Use the project's existing patterns and libraries.
6. **Scale out when the ledger is large.** If the open rows are more than fit comfortably in this context or turn, split them into self-contained briefs (requirement, files involved, how to verify) and hand them to subagents or parallel workers where the environment has them (`continuance` section 5). Run what comes back, update the rows, and loop until no row is open. Long runs are fine; compaction is not a stopping point.
7. **If the foundation is wrong** (finishing would mean building on a structure that evidently doesn't fit), run a `course-correction` checkpoint for that part only, and keep building everything that doesn't depend on it.
8. **Final audit** (`continuance`, section 6): re-read the goal, walk the ledger (every row `done`, `blocked` with `needs:`, or `out-of-scope` with the user's words), run the whole thing end to end, search the changes for placeholders again, and do the `production-bar` pass on what you built. Anything that's part of the goal and still unbuilt: build it and audit again.
9. **Report** in the `continuance` format: what was built and how to run it, evidence, true blockers only with exactly what's needed and confirmation that everything around them runs. No "next steps" or "known gaps" list of requested features. Optional extras, if any, clearly labeled.

Tests follow the usual rule: verify by running it now, and lock it down with `/keystone:harden` once you're happy with how it works.
