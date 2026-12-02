---
name: redteam
description: "Adversarial pre-mortem of a design, plan or codebase. Assumes it failed in production six months from now and works out how, across failure, abuse, scale, operations and change. Produces ranked failure scenarios with mitigations. Read-only. Invoke with /keystone:redteam <target>."
disable-model-invocation: true
argument-hint: "<design doc, plan, or code path>"
---

# /keystone:redteam

Target: $ARGUMENTS

Switch sides. The author's job was to make this work; yours is to make it fail. Be specific and concrete: a scenario with a trigger and a consequence beats a category name. This command **does not edit files**.

Load `interrogation` (grill-yourself mode) and `production-bar`.

## Steps

1. **Understand the target**: read it end to end, plus `ENGINEERING.md`, the decision log, and the code paths it touches. Write the intended behavior in three lines so you know what "failure" means.
2. **Pre-mortem framing.** "It is six months from now. This caused a serious incident. What happened?" Generate scenarios through each lens:
   - **Failure**: dependency down or slow, partial writes, duplicate or out-of-order delivery, clock skew, disk full, crash mid-operation, retry storms.
   - **Abuse**: malicious input, injection, privilege escalation, enumeration, resource exhaustion, supply chain.
   - **Scale**: 10× and 100× load, data growth, hot keys, fan-out, unbounded queues, pagination gaps.
   - **Operations**: bad deploy, rollback with migrated data, config drift, missing alerts, you come back after six months and can't remember how to deploy or debug it.
   - **Change**: the requirement most likely to change next, and how much of this breaks when it does; dependencies rot while the project sits untouched; you lose interest halfway through a migration.
   - **Assumptions**: each assumption in the design, inverted. What if it's false?
3. **Verify, don't speculate.** For each scenario, check the code or design: is it actually handled? Cite `file:line` or the doc section. Drop scenarios that are handled; keep them in a short "checked and handled" list.
4. **Rank** by likelihood × impact. For each surviving scenario: trigger, consequence, detection (would anyone notice?), mitigation (specific: pattern, library, test, alert), and severity P0-P3.
5. **Find the single point of failure** and **the most likely way this gets rewritten.** Call them out separately.

## Output

```
Red team: <target>
Intended behavior: ...

| # | Scenario | Lens | Likelihood | Impact | Detected? | Sev |
...
Details: per scenario — trigger → consequence; evidence; mitigation.
Single point of failure: ...
Most likely rewrite trigger: ...
Checked and handled: ...
```

Suggest `/keystone:harden` for mitigations in code, or `/keystone:decide` if a mitigation needs a design change.
