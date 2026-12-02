---
name: interrogation
description: "Resolve every open branch of a plan, spec or design by relentless, structured questioning, aimed at the user or at your own draft. Use when requirements are ambiguous or underspecified, before committing to an architecture or data model, when a plan has unstated assumptions, when the user asks to be grilled, challenged, stress-tested or interviewed about an idea, and before writing a spec or design doc. Also use on your own plans before presenting them, to catch the questions a reviewer would ask."
---

# Interrogation

A plan is a tree of decisions. Most bad designs come from branches nobody noticed were open. Interrogation walks the tree until every branch is resolved, deferred on purpose, or recorded as a risk.

## Two modes

- **Grill the user** (their plan, their idea): you ask, they answer. Used by `/keystone:grill` and `/keystone:shape`.
- **Grill yourself** (your own draft): you ask and answer, citing evidence from the code, docs or research; only questions you genuinely can't answer go to the user. Used inside `architect`, `redteam`, and before presenting any significant plan.

## Rules of engagement

1. **Map the tree first.** Before asking anything, list the decision branches: purpose and users, scope and non-goals, data model, interfaces, failure behavior, scale, security, operations, migration and rollout, success measure. Order them by how much downstream work depends on each one.
2. **Investigate before asking.** If the codebase, docs, manifests or a quick search can answer it, find the answer and state it. Ask the user only what only they know: intent, priorities, constraints, taste.
3. **One question at a time, highest leverage first.** Each question should change what gets built. If an answer wouldn't change anything, don't ask it.
4. **Always offer a recommended answer** with a one-line reason, so the user can answer "yes" quickly or push back with substance. Give 2-3 concrete options when the space is discrete.
5. **Follow the branch down.** When an answer opens sub-questions ("we'll use events" → ordering? replay? schema evolution?), resolve them before jumping to another branch.
6. **Push on soft answers.** "It should be fast" → how fast, at what load, measured where? "Probably fine" → what happens if it isn't?
7. **Name contradictions immediately**, quoting both statements.
8. **Track state visibly.** Keep a running ledger: resolved, deferred (with reason and what would settle it), risks accepted.
9. **Stop when the tree is resolved** or the user calls it. Don't pad with low-value questions.

## Question bank by branch

- **Intent**: who uses this (you, friends, the public), what job does it do, what does "working well" look like?
- **Scope**: what's explicitly out? What's the smallest version worth shipping?
- **Data**: source of truth? Shape? Size and growth? Retention? Who else reads or writes it?
- **Interfaces**: who calls this and how? Sync or async? Versioning and compatibility?
- **Failure**: what happens on partial failure, duplicate delivery, timeout, bad input, dependency down?
- **Scale**: peak and typical load? Latency budget? What breaks first at 10×?
- **Security**: trust boundaries? Authn/authz? Sensitive data? Audit needs?
- **Operations**: how do you run it, notice when it breaks, update it, and back up its data, without it becoming a chore?
- **Evolution**: what is most likely to change? Where must the seams be?

## Output

During the session: one question per turn with your recommended answer. At the end, the ledger:

```
Resolved:  <decision> — <answer> (<who/evidence>)
Deferred:  <decision> — <reason>, revisit when <trigger>
Risks:     <risk> — accepted because <reason>
```

If the session produced decisions worth keeping, offer to record them via `decision-records`.
