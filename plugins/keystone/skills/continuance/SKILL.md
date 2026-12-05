---
name: continuance
description: "Finish what was asked: build the whole request so it works end to end, instead of stopping at a first pass and listing what's left. Use whenever the user asks to build, implement, make, add, finish or complete something; during long multi-step builds; and especially whenever you are about to stop, write a final report or summary, or list remaining work, next steps, TODOs, \"not implemented\", \"left for later\", \"future work\" or \"you'll want to add\". Also use when resuming a build after a context break or interruption."
---

# Continuance

The common failure: asked to build something, the agent builds part of it, then stops with a tidy list of what isn't done. The list reads like diligence, but it is unfinished work handed back to the user. The user asked for the thing, not for a plan to finish the thing. Another session *could* pick it up; that is not a reason for this one to stop.

**Done means the whole request works end to end.** The unit of done is the user's request, not the session, the turn, or "a good first pass".

## 1. Completion ledger

At the start, write down every requirement:

- **Explicit**: everything the user named.
- **Implied by "complete"**: wired to a real entry point (route, command, menu, `main`), data persisted where the user expects it to survive a restart, the error and empty states a user will actually hit, the config it needs to run, and the one-line "how to run it".

Keep the ledger visible: the todo list, or for a long build a short file in the project (e.g. `docs/progress.md`) with one row per requirement and its status. Work until every row is done.

Build in **vertical slices**: one feature working from entry point to storage and back, then the next. A finished slice is usable on its own; five half-built layers are not.

## 2. Valid reasons to leave part of the request unbuilt

Only two:

1. **It needs something only the user can supply**: credentials or API keys, a paid account, hardware, an external approval, or a real design decision with trade-offs (a `course-correction` checkpoint).
2. **The user explicitly put it out of scope.**

Not valid reasons. Each of these means keep building:

- It's large, or it would take a while.
- It's "beyond this pass", "a good starting point", "a basic version for now".
- "Another agent or session could continue from here."
- "Left as an exercise", "you'll want to add X", "easy to extend later".
- Stubs, `TODO`s, `NotImplementedError`, `pass`-only bodies, mock or hard-coded data standing in for a real feature.

## 3. When a part is truly blocked

- **Build everything around the blocker**: the code path, the config entry, the interface. Leave exactly one clearly marked place where the missing input plugs in (an env var read at startup with a clear error, a single adapter to fill in), so supplying it finishes the job.
- **Ask for all blockers at once, early.** Spot them while building the ledger, not at the end. A key requested in the first ten minutes costs nothing; one discovered in the final report costs another round.

## 4. Long work

- **Keep going.** Don't stop at a natural pause to ask "shall I continue?" when the request already says to build it. Ask only for blockers and real design decisions.
- **Persist progress** (the ledger, plus a line on what's in flight) so an interruption can resume cleanly. That's a fallback for a hard stop, not a stopping point.
- On resuming, read the ledger and the code, run what exists, then continue with the next unfinished row.

## 5. Final audit before saying done

1. **Re-read the original request**, word by word. Compare it with the ledger; add anything the ledger missed.
2. **Walk the ledger.** Every row is done, blocked on the user, or explicitly out of scope.
3. **Run it end to end** the way the user would: start it from the real entry point, do the main things the request describes, hit an empty and an error case.
4. **Search your own changes** for `TODO`, `FIXME`, `stub`, `placeholder`, `NotImplemented`, `unimplemented!`, `pass`-only bodies, "coming soon", and mock or hard-coded data (`python "${CLAUDE_PLUGIN_ROOT}/scripts/slop_scan.py" <paths>` catches the markers).
5. Anything found that's part of the request: build it, then audit again.

## 6. Report

- **What was built and how to run it.** The command, the URL, the first thing to try.
- **Evidence**: what you ran and what you saw (`production-bar`, honest completion).
- **True blockers only**, each with exactly what's needed from the user and where it plugs in.
- **No "next steps" list of unbuilt requested features.** If the request isn't built, you aren't done.
- Ideas beyond the request may be offered briefly, clearly labeled as optional extras.

## How this fits with the rest of keystone

- **Complete functionality, not exhaustive tests.** Done means the features work end to end, verified by running them. Test suites still come once the design settles (`engineering-taste`, "Deliver first"; `/keystone:harden`).
- **Checkpoints pause only the dependent part.** A `course-correction` checkpoint is a legitimate stop for the part that depends on the open decision. Everything independent still gets built in the same turn.
- **Scope discipline still applies.** Complete means the request, not more. Don't add unrequested features, settings or abstractions to look thorough.

## Don't

- Don't end with "remaining work" or "next steps" that are parts of the request.
- Don't ship a stub, a mock or hard-coded sample data where the request asked for the real thing.
- Don't call a skeleton, a scaffold or a "first pass" done.
- Don't stop to ask permission to keep building what was already asked for.
- Don't save blocker questions for the final report.
- Don't pad the work with unrequested extras to make it look complete.
