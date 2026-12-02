---
name: prior-art
description: "Research what already exists before designing or building, and decide build vs. adopt vs. wrap with named design patterns. Use whenever you are about to design a new program, module, library, service, SDK, pipeline or architecture; choose a framework, library, database, protocol or file format; implement any algorithm or infrastructure concern (retries, caching, queues, parsing, auth, scheduling, sync, search, storage); or recommend \"best practices\". Use it even when you feel confident from memory, because remembered ecosystems are dated. Skip only for throwaway scripts."
---

# Prior art

Memory is a snapshot of an ecosystem that has moved on, skewed toward whatever was popular in the training data. The job here is to replace "what I remember" with "what exists now, and which of it fits".

The detailed playbook (search queries, currency checks, the pattern-by-force table) is in `references/research-playbook.md`. Read it for any architecture-level work.

## Procedure

1. **Frame first.** If the problem class isn't named yet, run `framing`.
2. **Read the project's existing choices.** Manifests, lockfiles, `ENGINEERING.md`, the decision log. What the project already depends on is the strongest prior; extend it unless it's wrong for the job.
3. **Search the landscape.** With the tools available (web search, docs fetch, registries, GitHub), find:
   - 2-4 libraries/tools in the class, with current version, last release, license, maintenance signal.
   - Relevant standards or specs (RFCs, formats, protocols) to implement to instead of inventing.
   - How one or two established projects solve the same problem (design docs, engineering blogs, source).
   - Known pitfalls (issue trackers, "gotchas", post-mortems).
4. **Decide build / adopt / wrap** for each concern, one line of reasoning each:
   - **Adopt** when a maintained library covers most of it acceptably. Default for security, parsing, time, crypto, concurrency, networking.
   - **Wrap** when it's right but its API would leak into your domain: put a port in front.
   - **Build** only for small, well-bounded domain logic, or when dependency cost truly exceeds build cost. Justify it.
5. **Name the patterns** you will use, and the ones you are deliberately not using (over-engineering is also a failure).

## If you cannot search

Say so plainly. Proceed from memory, but mark each version, ranking, or "current best practice" claim as unverified, and list what the user should check.

## Output

A compact landscape table, then the decisions:

| Candidate | Version / last release | License | Fit | Notes |
|---|---|---|---|---|

```
Decision: adopt <X> (wrapped behind <Port>) for <concern>, because <reason>
Patterns: <names> — not using <names>, because <reason>
Unverified: <claims from memory, if any>
```

For a full standalone report, the user can run `/keystone:survey`.
