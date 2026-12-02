---
name: course-correction
description: "Keep a refactoring mindset during implementation, and stop to ask the user when the current design is evidently wrong instead of patching around it. Use during any multi-step implementation, bug fix or feature in an existing codebase; whenever you add a special case, workaround, flag, adapter or second fix for the same class of bug; when a change touches many files or a test is hard to write; when you notice yourself fighting a framework or the existing structure; and whenever the user pushes back on results more than once. Also use before continuing a long task after a context break."
---

# Course correction

The common failure: an early design decision turns out to be wrong, and the agent keeps building on it. Each patch makes the next one harder, and the user only learns the design was wrong after a lot has been built on it. Sunk cost is not a reason to continue. The cheapest moment to change direction is the moment you have the evidence.

This skill has two parts: a **continuous refactoring habit** for small things, and a **tripwire + checkpoint** for big things, where the decision belongs to the user.

## 1. Continuous refactoring (small, inside your scope)

- **Make the change easy, then make the easy change.** If a feature would be awkward in the current structure, do a small preparatory refactor first (behavior-preserving, checked by running it), then add the feature.
- **Leave touched code better**: rename the misleading thing, extract the duplicated thing, delete the dead thing, within the files you are already changing.
- **Keep refactors and behavior changes in separate steps** so each is easy to review and revert.
- Don't expand scope silently: anything beyond the files you're touching goes into the report as a recommendation.

## 2. Tripwires (signals that the design is wrong)

Watch for these while you work. One is a yellow flag; two or more, or one strong one, triggers a checkpoint.

- You are adding a **special case or flag** to make the design fit a requirement it doesn't model.
- The **same class of bug** has appeared twice.
- A small change requires edits in **many unrelated places** (shotgun surgery).
- You are **fighting the framework/library**, working around its model instead of with it.
- A test is **hard to write** because the code under test can't be isolated.
- Data has to be **converted back and forth** between representations repeatedly.
- A core **assumption turned out false** (scale, ordering, uniqueness, single-tenant, synchronous...).
- **Performance** needs a different data structure or architecture than the one in place (`algorithmic-design`).
- The **user has corrected the output twice** in ways that point to the same underlying issue.
- You notice you're **reluctant to change something because of how much has been built on it.** That reluctance is itself the signal.

## 3. Checkpoint: stop and put it to the user

When a tripwire fires, pause the line of work that depends on the flawed decision. Don't silently patch, and don't silently re-architect.

**Scope the checkpoint narrowly.** Split the request into parts that depend on the open decision and parts that don't. Deliver the independent parts now, in a way that works under any of the options (e.g. tags and search behind a small storage interface), and checkpoint only the dependent part. A checkpoint that blocks everything the user asked for is as unhelpful as one that blocks nothing. Fix outright bugs you find along the way (data corruption, crashes) without asking.

Present a short checkpoint:

```
Design checkpoint: <one-line problem>
Evidence: <the tripwires observed, with file:line or examples>
Root cause: <which decision or assumption is wrong>
Options:
  A. Continue as is — cost now: low; cost later: <what it will cause>
  B. Local refactor of <area> — effort <estimate>, risk <...>, what it fixes
  C. Re-architect <part> — effort <estimate>, risk <...>, what it fixes
Recommendation: <option> because <reason>. Migration path: <incremental steps, keeping things working>
```

Then ask the user to choose. Give a recommendation; don't hand them a neutral menu. Prefer incremental migration paths (strangler fig, parallel implementation behind an interface, feature flags, expand/contract for schemas) over big-bang rewrites.

If the user isn't available, say so, pick the lowest-regret option (usually: finish the current safe step, don't build more on the flawed part), and lead your final report with the checkpoint.

## 4. After the decision

- If refactoring: note how you'll check behavior is unchanged (existing tests if any, otherwise a quick before/after run), refactor in small steps, and record the decision in the decision log if it changes architecture (`decision-records`).
- If continuing: record the known debt (location, cost, trigger to revisit) so it isn't forgotten.

## Don't

- Don't refactor broadly without asking when the change crosses module boundaries or public interfaces.
- Don't treat "the user asked for X" as a reason to hide that X is being built on a broken base; tell them.
- Don't oscillate: once a direction is chosen, give it a fair run unless new evidence appears.
