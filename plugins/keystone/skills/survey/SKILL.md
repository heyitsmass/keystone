---
name: survey
description: "Produce a prior-art landscape for a problem or technology choice: libraries, tools, standards, reference architectures, known pitfalls, and a build/adopt/wrap recommendation, all checked for currency. Invoke with /keystone:survey <problem or topic>."
disable-model-invocation: true
argument-hint: "<problem or technology area>"
---

# /keystone:survey

Topic: $ARGUMENTS

Load `framing` and then `prior-art` (read its `${CLAUDE_PLUGIN_ROOT}/skills/prior-art/references/research-playbook.md` in full). This command is the full-depth version of that discipline, producing a report the user can keep.

## Steps

1. **Frame** the topic as a problem class and list the properties that matter for this project (from `ENGINEERING.md` and the codebase if present).
2. **Research broadly**, using the tools available. Run several searches in parallel: libraries in the main language(s), standards/specs, how 2-3 well-known projects solve it, comparisons and benchmarks, pitfalls and post-mortems. For each candidate, check the registry or repo for latest release date, maintenance activity, license, and adoption signals.
3. **Include the non-obvious candidates**: a different paradigm (e.g. a database feature instead of a service), a managed service, or "don't build it" options. Look specifically for newer entrants that memory might miss.
4. **Evaluate** against the project's forces. Note where claims are from vendor docs versus independent sources.
5. **Recommend** build / adopt / wrap with reasoning, and the design patterns that fit.

## Report

Write to `docs/design/survey-<kebab-topic>.md` if the project has a `docs/` folder or the user wants a file; otherwise present it in chat.

```markdown
# Survey: <topic>  (as of <date>)

## Problem class and forces
## Landscape
| Candidate | Kind | Version / last release | License | Strengths | Weaknesses | Fit |
## Standards and specs
## How others do it
<2-3 short case notes with links>
## Pitfalls
## Recommendation
<build/adopt/wrap per concern; patterns; what to prototype first>
## Unverified / from memory
## Sources
```

Every factual claim about a current version, benchmark or maintenance status needs a source link, or goes under "Unverified".
