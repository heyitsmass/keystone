---
name: diverge
description: "Think outside the box for real. Generates structurally different approaches to a problem by attacking its hidden assumptions, tests them for distinctness, and converges on a recommendation with a de-risking experiment. Invoke with /keystone:diverge <problem>."
disable-model-invocation: true
argument-hint: "<problem or current approach>"
---

# /keystone:diverge

Problem: $ARGUMENTS

Load `divergence` and read its `${CLAUDE_PLUGIN_ROOT}/skills/divergence/references/reframing-toolkit.md` in full. Load `framing` too, so options don't reinvent a canonical primitive.

## Steps

1. **Understand the current state.** If the problem refers to existing code or a design, read it. Identify the current or obvious approach.
2. **Baseline.** Write that approach down and label it "Baseline".
3. **Goal and assumptions.** State the real goal in one line. List at least six assumptions embedded in the problem statement or current approach (where work happens, data shape, timing, who owns state, scale, that it must be built, that it must be exact...).
4. **Generate.** Produce at least six options, each from a different reframe aimed at a different assumption. At least one should eliminate the problem, at least one should borrow from another domain, and at least one should be uncomfortable (it challenges something the user probably treats as fixed).
5. **Distinctness test.** Check every pair against the axes in the toolkit. Replace near-duplicates. Show the test result briefly (a small axis table is ideal).
6. **Ground the strongest ones.** For the top 2-3, check feasibility quickly with `prior-art` (does tooling exist? who has done this?).
7. **Converge.** Score on 3-5 criteria from the user's goals. Recommend one. Name the safe fallback, what would change your mind, and a small experiment (under a day) that would de-risk the pick.

## Output format

```
Baseline: ...
Real goal: ...
Assumptions: 1. ... 6. ...

Options
  A. <name> — <2 lines>   reframe: <move> · attacks assumption <n>
  ...
Distinctness: <axis table or note>
Scores: <table>
Recommendation: <option> — because ...
Fallback: ...   Would change if: ...   Experiment: ...
```

Don't edit code in this command. Offer `/keystone:decide` to record the choice.
