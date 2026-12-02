---
name: framing
description: "Name the problem class, find its canonical primitive, and establish ground truth before solving. Use at the start of any non-trivial task, and especially when asked to compare, diff, verify, dedupe, sync, validate, migrate, parse, transform, schedule, cache, queue, search or rate-limit anything; when about to open a file to \"understand\" it before answering a question about it; when about to write a bespoke implementation of something that sounds like a textbook problem; or when about to pick a language, compiler, runtime or library version that the user did not specify. Trigger even on requests that look simple, like \"check whether these two JSON files are the same\"."
---

# Framing

The most expensive mistake is solving the wrong-shaped problem well. Framing takes a minute and decides whether the next hour is spent on a one-liner or a reinvention.

## 1. Restate the task as a problem class

Write one line: "This is **<class>** with **<the properties that matter>**."

- "Are these two JSON files equivalent?" → *semantic equality of semi-structured documents; key order and whitespace irrelevant; maybe volatile fields.*
- "Build a module that processes uploads reliably" → *durable at-least-once job processing with retries, idempotency and visibility.*
- "Find similar customer names" → *approximate string matching at N scale; precision vs. recall trade-off.*

If the class has a textbook name (diff, dedupe, sort, schedule, queue, cache, parse, search, consensus, rate-limit, checksum, shortest path, matching), a canonical answer almost certainly exists.

## 2. Pin down the semantic question

Most framing errors are about what the question *means*. Ask: what would count as "yes"? What differences matter and which do not? What is the cost of a false positive versus a false negative? If two readings lead to materially different work and the context doesn't settle it, ask the user one sharp question; otherwise choose the reading that best fits their goal and state it.

## 3. Reach for the canonical primitive

Look up the class in `references/solved-problems.md`. Use the class-level primitive first; descend to instance-level inspection only when the primitive can't answer the real question (and say why). Order of preference:

1. **Eliminate**: can the question be answered by something already present (a hash in metadata, a version field, git history, the build system)?
2. **Deterministic tool**: canonicalize-and-hash, schema validator, structural diff, query engine.
3. **Library**: a maintained implementation of the algorithm.
4. **Bespoke code**: only for the thin domain layer.

## 4. Ask how the data really arrives

The shape and path of real inputs often matter more than the algorithm: will the 200k records come as one export file or 200k small files? Is the folder local or on a network drive? Is it appended to or rewritten? Design the ingest path for the realistic case (bulk import from the likely export format, incremental updates), state the assumption, and make the other case easy to add.

## 5. Establish ground truth

Sort every constraint into one of three bins and act accordingly:

| Bin | Example | Action |
|---|---|---|
| Stated | "must run on Python 3.9" | Binding. |
| Discoverable | toolchain installed, repo conventions, lockfiles, CI images, `ENGINEERING.md` | Go and look: `--version`, read manifests. Binding once found. |
| Assumed | "probably needs to support old compilers" | **Not a constraint.** Choose the modern default. Label it if it shapes the design; ask only if reversing it later would be expensive. |

Never narrow the design space with an assumption you made up.

## Output

For small tasks, frame silently and just use the right tool. For anything substantial, open with a three-line frame:

```
Class: <problem class>; what "<the user's key word>" means here: <semantics>
Primitive: <canonical approach>, because <reason>
Ground truth: <stated + discovered facts>; assumed: <labeled defaults>
```
