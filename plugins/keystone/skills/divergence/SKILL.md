---
name: divergence
description: "Generate genuinely different solution options instead of variations of the first idea. Use whenever the user asks to think outside the box, brainstorm, find a novel, creative, unconventional, radical or \"10x\" approach, or asks \"is there a better way?\"; whenever a design decision has lasting consequences (data model, architecture, protocol, storage, concurrency model); and whenever you notice your options all share the same core idea. Also use when a previous attempt failed and you are about to try a small tweak of it."
---

# Divergence

The default failure is anchoring: idea #1, then #1 with a parameter changed, then another tweak. Fifty iterations later it's still the same neighborhood. Divergence changes the *frame*: where the work happens, what the data looks like, whether the problem needs to exist at all.

The full toolkit, distinctness test and a worked example are in `references/reframing-toolkit.md`. Read it whenever divergence is the point of the request.

## Procedure

1. **Write the baseline.** State the obvious answer explicitly and label it. This stops it silently shaping everything else, and gives every other option something to beat.
2. **Separate goal from assumptions.** What outcome does the user actually need? List the assumptions baked into the request about *how*: where it runs, who does the work, the data's shape, when it happens, that it must be built at all.
3. **Attack assumptions with reframes.** Use at least four different moves, each aimed at a different assumption:
   eliminate the problem · invert it · move it in time · move it in space · change the representation · change the abstraction level · drop a requirement · exaggerate scale · borrow from another domain · compose two existing tools · think like the adversary · ship the 10% version.
4. **Test distinctness.** Every pair of options must differ on at least two axes: locus of work, data representation, control flow, state ownership, build/adopt/eliminate, failure and scaling behavior. Merge near-duplicates and generate replacements until the set is wide.
5. **Converge deliberately.** Score against 3-5 criteria taken from the user's goals. Recommend one. Say what evidence would change your mind, and offer a cheap experiment to de-risk a bold pick.

Do it in one wide pass, not a chain of increments.

## When a previous attempt failed

Don't patch it by default. First ask which *assumption* the failure disproved, then reframe against that assumption. A tweak is right only when the failure was clearly local.

## Output

```
Baseline: <the obvious approach>
Assumptions challenged: <list>
Options:
  A. <name> — <one line>  [reframe: <move>]
  B. ...
Comparison: <small table on the user's criteria>
Pick: <option>, because <reason>. Would change if: <evidence>. De-risk with: <experiment>.
```
