# Divergent thinking: what "outside the box" actually requires

Read this when the user asks for novel, creative, unconventional, or "outside the box" solutions, or when the `divergence` skill needs its full toolkit.

## Contents
- The failure mode
- Procedure
- The reframing toolkit
- Distinctness test
- Convergence
- Worked sketch

## The failure mode

The default behavior is **anchoring and paraphrase**: produce idea #1, then idea #2 = idea #1 with one parameter changed, then #3 = another small tweak. Fifty iterations later you are still in the same neighborhood. Real divergence changes the *frame*, not the details.

## Procedure

1. **Write the obvious answer first, explicitly, and label it "baseline".** Getting it out of your head stops it silently shaping everything else. It is also the benchmark every other option must beat or differ from.
2. **Extract the real goal and the assumed constraints.** Ask: what outcome does the user actually want? Which parts of the problem statement are requirements, and which are inherited assumptions about *how*? List the assumptions.
3. **Apply at least four reframes** from the toolkit below, each against a different assumption.
4. **Run the distinctness test** on the resulting set. Discard or merge near-duplicates and generate replacements.
5. **Evaluate and converge** with explicit criteria. Recommend one, say what would change your mind.

Do this in a single pass. The goal is a *wide* set up front, not a long chain of increments.

## The reframing toolkit

Each move forces the search into a different region.

- **Eliminate the problem.** Can the need disappear if upstream or downstream changes? (Don't compare the files: make the producer emit a content hash. Don't build the sync: make one side the source of truth.)
- **Invert it.** Solve the opposite or work backwards from the desired end state. (Instead of detecting bad input, make bad input unrepresentable.)
- **Move it in time.** Do it earlier (precompute, build-time, ahead-of-time) or later (lazy, on demand, eventually).
- **Move it in space.** Push the work to the client, the database, the edge, the compiler, the OS, or a different team's system.
- **Change the data model or representation.** A different structure often dissolves the algorithm: graph instead of table, log instead of state, columnar instead of row, tree instead of flat, bitmap instead of set.
- **Change the abstraction level.** Go up (a DSL, declarative config, rules engine, code generation) or down (a lower-level primitive, a kernel feature, a hardware capability).
- **Remove a "requirement".** Drop each constraint in turn and ask what becomes possible, then ask whether a cheap partial version of that is achievable within the real constraints.
- **Exaggerate.** 1000× the scale, 1000× smaller, zero latency, zero budget, one person, a million users. Extremes reveal different architectures.
- **Borrow from another domain.** How do databases, compilers, game engines, networks, logistics, biology, or finance solve the structurally similar problem? (Garbage collection → cache eviction; TCP congestion control → request throttling; git's content-addressing → dedupe.)
- **Combine two existing things.** Find two mature tools whose composition does it with little new code.
- **Use the adversary's view.** How would you break this, or what would make it fail? Design around that.
- **Delete the feature.** What if you simply didn't build it, or shipped the 10% version that serves 90% of the need?

## Distinctness test

For every pair of options, answer: *if the first were chosen, would the second still be a meaningfully different system?* Compare along these axes; options should differ on at least two:

- Where the work happens (client / server / DB / build-time)
- Core data representation
- Control flow (pull / push / event-driven / batch)
- Who owns the state
- Build vs. adopt vs. eliminate
- Failure and scaling characteristics

If two options differ only in a constant, a library choice within the same design, or naming, they are one option.

## Convergence

Score options on 3-5 criteria that come from *this* user's goals (e.g. time-to-value, operational burden, correctness guarantees, performance, reversibility, novelty if explicitly wanted). Show the comparison briefly. Pick one. If the most creative option is risky, say so and offer the safe fallback plus a cheap experiment that would de-risk it.

Novelty is not the aim by itself. The aim is that the chosen design was selected from a genuinely wide field rather than being the first thing that came to mind.

## Worked sketch

Task: "Think outside the box: how do we keep two large JSON config trees in sync across 50 services?"

- Baseline: a script that fetches both, loops over keys, reports mismatches.
- Eliminate: single source of truth; services pull from it, nothing to sync.
- Move in time: validate at build; fail CI when a service's config hash differs from the registry's.
- Change representation: content-addressed configs (hash per subtree, Merkle tree), so equality is a root-hash comparison and drift localizes in O(log n).
- Borrow: GitOps reconciliation loop (desired vs. actual state) as used by Kubernetes controllers.
- Change abstraction: typed schema plus generated code so invalid divergence doesn't compile.

Six structurally different options from six different assumptions, not six variations of "loop over keys".
