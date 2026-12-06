# Engineering slop catalog

Each entry: the tell, why it hurts, and the fix. `[scan]` marks tells that `scripts/slop_scan.py` detects mechanically; the rest need judgment.

## Contents
- A. Approach and design
- B. Reliability
- C. Performance
- D. Testing
- E. Security
- F. Communication

## A. Approach and design

**A1. Instance before class.** Reading a file to infer its schema and looping over items to compare, validate or dedupe. *Hurts:* slow, misses edge cases (ordering, duplicates, float formats). *Fix:* name the class; use the canonical primitive (`${CLAUDE_PLUGIN_ROOT}/skills/framing/references/solved-problems.md`).

**A2. Reinvented wheel.** Hand-written retry loops `[scan]`, regex parsers for HTML/JSON/CSV `[scan]`, ad-hoc caches, queues, schedulers, date arithmetic, string-built SQL `[scan]`. *Hurts:* every bug the library already fixed returns. *Fix:* adopt or wrap a maintained library; build only the domain layer.

**A3. Phantom constraints.** Targeting old language levels, avoiding modern syntax, shunning dependencies with no stated reason. *Fix:* read manifests and `--version`; greenfield uses current stable; label any assumption.

**A4. Memory as fact.** Library choice, version numbers or "best practice" asserted from memory. *Fix:* verify with search/registry when stakes justify it; otherwise flag as unverified.

**A5. First idea shipped.** One option, no comparison. *Fix:* `divergence`, at least three structural alternatives for consequential choices.

**A6. Pattern-free architecture.** Business logic mixed with I/O, no seams, global state `[scan: module-level mutable globals]`. *Fix:* ports and adapters, dependency injection at the boundary, named patterns.

**A7. Speculative abstraction.** Abstract base with one implementation, factory for one product, config for things that never vary. *Fix:* delete it; add the seam when a second case appears or testing demands it.

**A8. Shallow modules.** Many tiny pass-through classes/functions that each do almost nothing. *Fix:* merge into deep modules with small interfaces.

**A9. Stringly typed domain.** Status as free strings, dicts as objects, IDs as bare ints shared across kinds. *Fix:* enums, value types, schemas.

**A10. Regex as a grammar.** Nested, quoted, escaped or specified input parsed with regex/split. *Fix:* the format's real parser, or a grammar and parser (`language-engineering`, `/keystone:grammar`).

**A11. Dated idioms.** Code written for an old version of the language when the project's real version has clearer, safer constructs. *Fix:* check the version; use current idioms (`performance-engineering/references/language-leverage.md`).

**A12. Sunk-cost design.** The third workaround or special case on a structure that doesn't fit; the same bug class twice; shotgun surgery. *Fix:* stop and run a checkpoint with the user (`course-correction`, `/keystone:checkpoint`).

## B. Reliability

**B1. Swallowed errors.** `except: pass`, `catch {}`, `except Exception` without re-raise `[scan]`. *Fix:* catch specific errors, add context, propagate or handle deliberately.

**B2. Unbounded I/O.** HTTP/DB calls without timeouts `[scan: requests without timeout]`, unbounded reads, no pagination. *Fix:* timeouts, limits, streaming, backpressure.

**B3. Sleep-based coordination.** `sleep` to wait for readiness or to retry `[scan]`. *Fix:* proper readiness signals; backoff with jitter via a library.

**B4. Non-idempotent retries.** Retrying writes that can double-apply. *Fix:* idempotency keys, upserts, outbox pattern.

**B5. Placeholder code.** `TODO`, `FIXME`, `NotImplementedError`, `pass` bodies shipped as done `[scan]`. *Fix:* implement, or report it explicitly as not done.

**B6. Print debugging as logging.** `print`/`console.log` in library or service code `[scan]`. *Fix:* structured logger with levels and context.

## C. Performance

**C1. Adjective performance.** Claims of speed with no complexity or numbers. *Fix:* state Big-O for the hot path; benchmark (`/keystone:measure`).

**C2. Accidental quadratic.** Membership tests on lists inside loops, string concatenation in loops, N+1 queries. *Fix:* sets/maps, builders/joins, batched queries.

**C3. Load-it-all.** Reading whole files/tables into memory when size is unbounded. *Fix:* stream or chunk.

**C4. Habitual data structure.** List used as a queue (`pop(0)`, `insert(0, ...)`, `shift()`) `[scan]`; full sort to get min/max/top-k `[scan]`; re-sorting after each insert; linear scans for ranges. *Fix:* derive the structure from the operation profile (`algorithmic-design`).

**C5. Unconfigured toolchain.** Benchmarking or shipping debug builds; no release profile; LTO/PGO/AOT/runtime settings never considered for performance-critical code. *Fix:* `performance-engineering`, `/keystone:tune`.

**C6. Optimizing blind.** Changes made "for speed" without a profile showing the code is hot. *Fix:* profile first; keep only measured wins.

## D. Testing

**D1. Decorative tests.** Asserting the mock returned what it was told to, asserting `True`, snapshotting everything. *Fix:* assert behavior that a real bug would break; mutation-test mentally ("would this fail if I flipped this condition?").

**D2. Happy path only.** No empty, huge, malformed, concurrent or failure-injection cases. *Fix:* property-based tests for invariants; explicit edge-case table.

**D3. Untested claim of passing.** Saying tests pass without running them. *Fix:* run them; paste the command and the result summary.

## E. Security

**E1. Injection-prone construction.** f-string/concatenated SQL or shell commands `[scan]`, `eval`/`exec` on input `[scan]`, `shell=True` `[scan]`. *Fix:* parameterized queries, argument arrays.

**E2. Secrets in code** `[scan: high-entropy assignments named key/secret/token/password]`. *Fix:* env or secrets manager.

**E3. Home-made crypto or auth.** Custom hashing for passwords, MD5/SHA1 for security `[scan]`. *Fix:* vetted libraries (argon2/bcrypt, libsodium, the platform's auth).

**E4. Disabled verification.** `verify=False`, `rejectUnauthorized: false` `[scan]`. *Fix:* fix the trust chain instead.

## F. Communication

**F1. Vague completion.** "Implemented and working" without evidence. *Fix:* what ran, results, what's unverified.

**F2. Buried assumptions.** Decisions made silently. *Fix:* list assumed constraints and choices in one compact block.

**F3. Over-reporting.** Pages of narration around a small change. *Fix:* lead with the result; detail on request.

**F4. Stopping short.** Ending with "next steps", "remaining work", "left for later" or "known gaps (all recorded)" that are parts of the request, counting "interface-only" rows as progress, or calling a scaffold with stubs and mock data done, when nothing only the user can supply is missing. *Hurts:* the user asked for the thing and gets a to-do list; the unfinished parts are usually the hard ones. *Fix:* keep a completion ledger (`.keystone/ledger.md`), ask for true blockers early, build the rest (scaling out to subagents when it's large), audit before reporting (`continuance`, `/keystone:finish`).
