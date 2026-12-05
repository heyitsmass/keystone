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
3. **Build the ledger.** One row per requirement: `requirement | status | evidence`, where status is one of *works*, *partial*, *stubbed*, *missing*, *blocked-on-user*, and evidence is what you ran or the `file:line` you read. Put it in the todo list, and for a large job in `docs/progress.md` so an interruption can resume.
4. **Ask once, early, for true blockers**: credentials, paid accounts, hardware, external approvals, or real design decisions (per `continuance`). Ask for all of them in one message. Don't wait for the answers: carry on with everything that doesn't depend on them, and build the code path around each blocker so the missing input plugs into one marked place.
5. **Build every partial, stubbed and missing row**, in vertical slices: one feature working end to end, run it, mark the row done, next. Replace stubs and mock data with the real thing. Use the project's existing patterns and libraries.
6. **If the foundation is wrong** (finishing would mean building on a structure that evidently doesn't fit), run a `course-correction` checkpoint for that part only, and keep building everything that doesn't depend on it.
7. **Final audit** (`continuance`, section 5): re-read the goal, walk the ledger, run the whole thing end to end, search the changes for placeholders again, and do the `production-bar` pass on what you built. Anything that's part of the goal and still unbuilt: build it and audit again.
8. **Report** in the `continuance` format: what was built and how to run it, evidence, true blockers only with exactly what's needed. No "next steps" list of requested features. Optional extras, if any, clearly labeled.

Tests follow the usual rule: verify by running it now, and lock it down with `/keystone:harden` once you're happy with how it works.
