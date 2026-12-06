---
name: continuance
description: "Finish what was asked: build the whole request so it works end to end, instead of stopping at a first pass and listing what's left. Use whenever the user asks to build, implement, make, add, finish or complete something; whenever they say to keep going \"until done\", \"until there are no gaps\" or the like; during long multi-step builds; and especially whenever you are about to stop, write a final report or summary, or list remaining work, known gaps, next steps, TODOs, \"not implemented\", \"left for later\", \"future work\" or \"you'll want to add\". Also use when resuming a build after a context break, compaction or interruption."
---

# Continuance

The common failure: asked to build something, the agent builds part of it, then stops with a tidy list of what isn't done. The list reads like diligence, but it is unfinished work handed back to the user. The user asked for the thing, not for a plan to finish the thing. Another session *could* pick it up; that is not a reason for this one to stop.

**Done means the whole request works end to end.** The unit of done is the user's request, not the session, the turn, or "a good first pass".

**Completion directives are instructions, not encouragement.** "Continue until there are no gaps", "until it's done", "keep going until everything works", "build it completely", "don't stop until…": these set the stop condition. You stop when the ledger is empty, except for true blockers (section 4). Ending with a list of gaps under such a directive is disobeying the user, however well the gaps are documented. Hours of work are fine; the user asked for them.

## 1. Completion ledger

At the start, write down every requirement:

- **Explicit**: everything the user named.
- **Implied by "complete"**: wired to a real entry point (route, command, menu, `main`), data persisted where the user expects it to survive a restart, the error and empty states a user will actually hit, the config it needs to run, and the one-line "how to run it".

For any multi-step build, keep the ledger in `.keystone/ledger.md` at the project root, in exactly this format:

```
# Completion ledger
Request: <the user's request, quoted or one line>
| # | Requirement | Status | Evidence / needs |
|---|---|---|---|
| 1 | Import Bookly CSV | done | ran `shelf import bookly.csv`: 9 added |
| 2 | Year export | open | |
| 3 | Notion sync | blocked | needs: NOTION_TOKEN from user (asked); built and tested against local mock |
```

- **Status** is one of `open`, `in-progress`, `done`, `blocked`, `out-of-scope`.
- `done` carries evidence: what you ran and what you saw.
- `blocked` must say `needs:` and name what only the user can supply (section 4).
- `out-of-scope` must cite where the user said so.
- Update a row the moment its status changes.

keystone's ledger gate hook refuses to let the session end while rows are still open. That is intended: the way past it is to finish the row.

Build in **vertical slices**: one feature working from entry point to storage and back, then the next. A finished slice is usable on its own; five half-built layers are not.

## 2. Valid reasons to leave part of the request unbuilt

Only two:

1. **It is truly blocked** on something only the user can supply (section 4).
2. **The user explicitly put it out of scope.**

Not valid reasons. Each of these means keep building:

- It's large, or it would take a while, or the context is filling up (section 5).
- It's "beyond this pass", "a good starting point", "a basic version for now".
- "Another agent or session could continue from here."
- "Left as an exercise", "you'll want to add X", "easy to extend later".
- It's written down: "known", "recorded", "tracked in STATUS".
- Stubs, `TODO`s, `NotImplementedError`, `pass`-only bodies, interfaces with no implementation, mock or hard-coded data standing in for a real feature.

## 3. Recorded is not resolved

Writing a gap into STATUS, the ledger or the notes doesn't close it. The canonical failure, after hours of work on a request that said "continue building until there are no further gaps":

> Remaining known gaps (all recorded): real data flowing to the UI, inference against a user-installed model, an effect send, and the interface-only rows (sync, transport, API, undo) in STATUS.

None of these was a stopping point:

- **Real data flowing to the UI**: pure wiring. Nothing blocks it.
- **Inference against a user-installed model**: looks like a user blocker, isn't. Get an open model or a small test model, build and run the whole path, and make the user's own model plug in by path or config.
- **An effect send**: an unbuilt feature.
- **Interface-only rows**: an interface with no implementation is a missing feature, not a done row. Listing it as progress hides the gap.

The right move was to keep building, splitting the rows across subagents (section 5), until the ledger was empty.

## 4. What counts as blocked

A row is blocked only if you cannot proceed even by obtaining the thing yourself or substituting a stand-in:

- **Blockers**: secrets or credentials only the user has, paid accounts, physical hardware, external approvals, a real design decision with trade-offs (a `course-correction` checkpoint).
- **Not blockers**: anything you can download or generate (open models, sample data, test fixtures, fonts, datasets); anything you can simulate for development (a local mock server to develop against, while still building the real client); work that is heavy or slow; tech you haven't used before.

For a true blocker:

- **Build and run everything up to it with a stand-in**, so only the user's input is missing. Leave exactly one clearly marked place where it plugs in (an env var read at startup with a clear error, a single adapter to fill in), so supplying it finishes the job.
- **Ask for all blockers at once, early.** Spot them while building the ledger, not at the end. A key requested in the first ten minutes costs nothing; one discovered in the final report costs another round.

## 5. Long work: scale out, don't stop

- **Keep going.** Don't stop at a natural pause to ask "shall I continue?" when the request already says to build it. Ask only for blockers and real design decisions.
- **Capacity is not a blocker.** When the remaining work is more than fits comfortably in this context or turn, split the open rows into self-contained briefs (the requirement, the files involved, how to verify it) and hand them to subagents or parallel workers where the environment has them: the Agent tool in Claude Code, the task/subagent tool in OpenCode. Otherwise keep going sequentially. Review what comes back against the ledger by running it, update the rows, and loop until the ledger is empty.
- **Compaction is not a stopping point.** The ledger file carries the state across it, and after compaction or a resume keystone re-injects the request and the open rows. Long runs, hours if need be, are expected when the user asked for completeness. keystone's note that the context is filling up is a reminder not to rush, not a cue to wrap up.
- **On resuming**, read `.keystone/ledger.md` and the code, run what exists, then continue with the next open row.

## 6. Final audit before saying done

1. **Re-read the original request**, word by word. Compare it with the ledger; add anything the ledger missed.
2. **Walk the ledger.** Every row is `done` with evidence, `blocked` with `needs:`, or `out-of-scope` with the user's words. Any `open` or `in-progress` row means go back to building.
3. **Run it end to end** the way the user would: start it from the real entry point, do the main things the request describes, hit an empty and an error case.
4. **Search your own changes** for `TODO`, `FIXME`, `stub`, `placeholder`, `NotImplemented`, `unimplemented!`, `pass`-only bodies, "coming soon", and mock or hard-coded data (`python "${CLAUDE_PLUGIN_ROOT}/scripts/slop_scan.py" <paths>` catches the markers).
5. Anything found that's part of the request: build it, then audit again.

## 7. Report

- **What was built and how to run it.** The command, the URL, the first thing to try.
- **Evidence**: what you ran and what you saw (`production-bar`, honest completion).
- **True blockers only**, each with exactly what's needed from the user, where it plugs in, and confirmation that everything around it is built and running against a stand-in.
- **No "next steps", "remaining gaps" or "known gaps" list of unbuilt requested features.** Under a completion directive there is no gaps section at all. If you have one to write, you aren't done.
- Ideas beyond the request may be offered briefly, clearly labeled as optional extras.

## How this fits with the rest of keystone

- **Complete functionality, not exhaustive tests.** Done means the features work end to end, verified by running them. Test suites still come once the design settles (`engineering-taste`, "Deliver first"; `/keystone:harden`).
- **Checkpoints pause only the dependent part.** A `course-correction` checkpoint is a legitimate stop for the part that depends on the open decision. Everything independent still gets built in the same turn.
- **Repeated identical failures mean a root cause, not another retry.** When keystone says a command has failed the same way three times, stop trying variations and find out why; if the fix needs a design change, that's a checkpoint.
- **Scope discipline still applies.** Complete means the request, not more. Don't add unrequested features, settings or abstractions to look thorough.

## Don't

- Don't end with "remaining work", "next steps" or "known gaps (all recorded)" that are parts of the request.
- Don't count a recorded gap, an interface or a stub as progress.
- Don't ship a stub, a mock or hard-coded sample data where the request asked for the real thing.
- Don't call a skeleton, a scaffold or a "first pass" done.
- Don't call something blocked that you could download, generate or simulate.
- Don't stop because the work is long or the context is full: scale out.
- Don't stop to ask permission to keep building what was already asked for.
- Don't save blocker questions for the final report.
- Don't pad the work with unrequested extras to make it look complete.
