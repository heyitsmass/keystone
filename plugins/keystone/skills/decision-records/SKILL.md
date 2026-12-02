---
name: decision-records
description: "Make consequential technical choices explicit with a small trade-off comparison, and keep a short decision log so future-you knows why things are the way they are. Use when choosing between libraries, frameworks, databases, protocols, architectures, data models, file formats or hosting; when a design discussion reaches a conclusion worth keeping; when the user asks \"which should I use\", \"X vs Y\" or \"why did we do X\"; and at the end of architecture or grilling sessions. Use it whenever a choice would be annoying to reverse."
---

# Decision records

Six months from now, the user will look at their own project and wonder why it uses X instead of Y, and either re-research it from scratch or rip it out without knowing what it was protecting against. A few lines written at decision time prevent that. The value is in the thinking it forces, not the paperwork.

## Is it worth recording?

Record it if reversing it would take more than an evening, it constrains other parts of the project, it was non-obvious, or you rejected the "obvious" choice. Otherwise a code comment or commit message is enough.

## Compare before deciding

1. Gather at least three options. If you have fewer, run `divergence`. "Don't build it / use something existing / defer" is often one of them.
2. Pick 3-5 criteria that matter for this person and project: correctness, performance at the real expected scale, effort to build, effort to run and maintain alone, running cost, ecosystem health, what they'll learn, how easy it is to change later.
3. Back each judgment with evidence (docs, benchmarks, issue tracker, code). Mark guesses as guesses.
4. Recommend one, and state what would make you revisit.

## Where to record

Default: one append-only file, `docs/decisions.md`, newest at the top. If the repo already uses another convention (an `adr/` folder, a DECISIONS file, a wiki), follow it.

```markdown
## YYYY-MM-DD: <Decision as a statement, e.g. "Use SQLite with WAL instead of Postgres">

**Context:** <what prompted it, the constraints that mattered, expected scale>
**Options:** <A> — <one line> · <B> — <one line> · <C> — <one line>
**Decision:** <chosen option>, because <decisive reasons>.
**Trade-offs accepted:** <what this costs>
**Revisit if:** <concrete trigger: data outgrows X, need multi-device sync, library goes unmaintained>
```

Keep each entry to roughly 5-15 lines. When a decision is reversed, add a new entry that links back to the old one instead of editing history.
