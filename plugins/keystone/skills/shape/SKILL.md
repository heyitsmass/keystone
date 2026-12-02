---
name: shape
description: "Turn a rough idea into a sharp, buildable brief before any code is written. Grills the user on the decisions that matter, frames the problem class, checks prior art at a high level, and writes docs/design/<name>-brief.md. Invoke with /keystone:shape <idea>."
disable-model-invocation: true
argument-hint: "<idea or feature>"
---

# /keystone:shape

Idea: $ARGUMENTS

Most rework comes from building the wrong thing well. Shaping is cheap; do it properly.

## Steps

1. **Context.** Read `ENGINEERING.md` and relevant code if they exist.
2. **Frame.** Load the `framing` skill. Name the problem class and the user-visible job. Write the three-line frame.
3. **Grill.** Load the `interrogation` skill in grill-the-user mode. Cover at least: intent and success measure, users, scope and the smallest valuable version, non-goals, data and its source of truth, failure behavior that users would notice, scale, and hard constraints. One question at a time, each with your recommended answer. Investigate the codebase instead of asking whenever you can.
4. **Quick prior-art scan.** Load `prior-art` lightly: is there a product, library or established pattern that does most of this? If so, the brief should say "adopt/integrate X" rather than "build".
5. **Appetite.** Agree how much this is worth (a day, a week, a quarter). Scope to the appetite rather than estimating an unbounded scope.
6. **Write the brief** to `docs/design/<kebab-name>-brief.md`:

```markdown
# <Name> — brief

## Problem
<who has it, what they do today, why it matters; problem class>

## Success looks like
<observable outcomes, with numbers where possible>

## Appetite
<time/complexity budget>

## Shape of the solution
<the approach at the level of components and flows, not code; prior art to adopt>

## Rabbit holes
<known traps and how the brief avoids them>

## Out of scope
- ...

## Open questions
<deferred branches, and what would settle each one>
```

7. **Close** with the brief's path and the suggested next step: `/keystone:architect` for anything with real structure, or direct implementation for small work.
