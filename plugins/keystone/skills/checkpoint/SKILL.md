---
name: checkpoint
description: "Stop and assess whether the current design or approach is still right, mid-project or mid-task. Gathers evidence of design strain (workarounds, repeated bug classes, shotgun surgery, fighting frameworks, wrong data structures), identifies the wrong decision, and proposes continue / refactor / re-architect options with an incremental migration path for the user to choose. Read-only until the user decides. Invoke with /keystone:checkpoint [area or concern]."
disable-model-invocation: true
argument-hint: "[area, module, or concern]"
---

# /keystone:checkpoint

Focus: $ARGUMENTS (if empty: the work done in this session and the code it touched)

Load `course-correction`, plus `engineering-taste` and `algorithmic-design`. This command **does not edit files** until the user chooses an option.

## Steps

1. **Reconstruct the intent.** What were we trying to build, and what design did we choose for it (from the conversation, `docs/design/`, the decision log, `ENGINEERING.md`)? State it in three lines.
2. **Collect evidence of strain**, concretely:
   - Recent diffs/commits in the area: special cases, flags, adapters, duplicated logic, TODOs (`git log -p`, `git diff`).
   - Bug history: the same class of bug recurring.
   - Change amplification: how many files did the last few features touch?
   - Test pain: mocks of mocks, untestable units, slow or flaky tests.
   - Data-structure and performance fit for the actual workload (`algorithmic-design` operation profile).
   - Framework friction: workarounds against a library's model.
   - Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/slop_scan.py" <paths>` for mechanical signals.
3. **Diagnose.** Which decision or assumption is wrong? Separate root cause from symptoms. If nothing is wrong, say so plainly: a clean bill of health is a valid outcome, and so is "small local refactor only".
4. **Options.** Continue as is, local refactor, re-architect (and anything in between). For each: effort, risk, what it fixes, what it costs later if not done. Load `divergence` if the options are thin.
5. **Migration path** for the recommended option: incremental, keeping the system working at each step (strangler fig, branch by abstraction, expand/contract), with the first step small enough to do today.
6. **Present the checkpoint** in the `course-correction` format, with your recommendation, and ask the user to choose. On their decision, offer a decision-log entry (`decision-records`) and then proceed (refactors follow `/keystone:deepen` discipline: tests first, small verified steps).
