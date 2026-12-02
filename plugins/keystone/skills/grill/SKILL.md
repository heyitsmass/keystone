---
name: grill
description: "Get relentlessly interviewed about a plan, design, spec or idea until every branch of the decision tree is resolved, deferred on purpose, or recorded as a risk. Invoke with /keystone:grill <plan, file path, or topic>."
disable-model-invocation: true
argument-hint: "<plan, file, or topic>"
---

# /keystone:grill

Subject: $ARGUMENTS

Load the `interrogation` skill and run it in **grill-the-user** mode on the subject above. If the subject is a file path, read it first. If it refers to code, read the relevant code.

## How to run it

1. **Map the tree silently**, then show the user a one-line list of the branches you'll cover, ordered by leverage. Let them reorder or skip.
2. **Answer what you can yourself.** Before each question, check whether the codebase, `ENGINEERING.md`, the decision log or a quick search settle it. If so, state the answer and move on.
3. **One question per message.** Each comes with your recommended answer and its reason, plus 2-3 options when the space is discrete. Keep questions concrete: "If the payment webhook arrives twice, what happens?" beats "How do you handle duplicates?"
4. **Drill down** each branch until its sub-questions are resolved before moving on. Challenge soft answers with numbers and scenarios. Call out contradictions with quotes.
5. **Bring in outside knowledge.** When the user's answer conflicts with a well-known pitfall or a better-established approach, say so and cite it (load `prior-art` if you need to check).
6. **Keep the ledger** (resolved / deferred / risks) and show it whenever the user asks, and at the end.

## Ending

Stop when the tree is resolved or the user says stop. Present the final ledger, then offer to:
- record the important decisions in the decision log (`decision-records`), and/or
- update the plan or spec file with the resolutions.

Don't edit files unless the user agrees.
