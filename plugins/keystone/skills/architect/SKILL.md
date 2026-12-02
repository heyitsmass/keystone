---
name: architect
description: "Design a new program, service, module or subsystem the way an expert engineer would, sized for a solo builder. Runs the full pipeline (frame, ground truth, prior-art research, structurally different options, decisions as the decision log, self-grilling, design doc, phased build plan) before any implementation. Invoke with /keystone:architect <system or module>."
disable-model-invocation: true
argument-hint: "<system, module, or brief path>"
---

# /keystone:architect

Target: $ARGUMENTS

This is the heavyweight command. It exists because "spend a few minutes hand-rolling it" is how backbone modules end up rewritten. Do every phase; keep each phase's written output tight. No implementation code until the design is approved.

Load `engineering-taste` now. Load the other disciplines at the phase that names them.

Size the design for the person building it: usually one person, in their spare time. Prefer few moving parts (one deployable, embedded or single-database storage, in-process queues where durability allows) and free or cheap hosting. Recommend heavier infrastructure only when the workload demands it, stating its cost in time and money. Expert-quality thinking, without team process.

## Phase 0: Inputs
Read `ENGINEERING.md`, any brief in `docs/design/`, the decision log, and the code this will live in or integrate with. If the target is vague and no brief exists, recommend `/keystone:shape` first, or run a short `interrogation` (5 questions max) on intent, scale, constraints and non-goals.

## Phase 1: Frame and ground truth (`framing`)
- Problem class for the system as a whole and for each major concern inside it (storage, messaging, API, auth, scheduling...).
- Stated / discovered / assumed constraints. Verify the toolchain. Greenfield means current stable versions; never invent a compatibility ceiling.
- Quality attributes in priority order (e.g. correctness > ease of running it alone > latency > cost), with numbers where known.

## Phase 2: Prior art (`prior-art`, full playbook)
For each major concern: libraries/services/standards with currency checks, how established systems solve it, pitfalls. Build / adopt / wrap per concern. Use parallel searches. If no search tools are available, say so and flag unverified claims.

## Phase 3: Options (`divergence`)
At least three structurally different architectures (for example: modular monolith with a DB-backed queue; event-driven services; a workflow engine; a managed-service composition). Distinctness-tested. Include the simplest thing that could work as one of them.

## Phase 4: Decide (`decision-records`)
Trade-off comparison against the quality attributes. Pick. Draft a decision-log entry for the architecture and for each other decision that would be painful to reverse (marked proposed until the user approves).

## Phase 5: Detailed design
- **Components** and their responsibilities, as deep modules with small interfaces. Name the patterns (ports and adapters, repository, outbox, saga, strategy, pipeline...) and where each applies, and the patterns deliberately not used.
- **Interfaces**: key types and signatures, API contracts, events and their schemas, versioning.
- **Data**: model, source of truth, consistency guarantees, migrations, retention.
- **Failure model**: timeouts, retries and idempotency, backpressure, partial failure, poison messages, degradation.
- **Work placement** (`workload-orchestration`): each unit of work's latency lane (inline, queued, batch, precomputed), the queues and bounded pools that run it, priorities, and the concurrency model.
- **Data flow** (`data-efficiency`): where data streams instead of loading, what is reused or cached (with lifecycle), and which serialization format crosses each boundary.
- **Core data structures and algorithms** (`algorithmic-design`): for each hot collection or computation, the operation profile and the chosen structure/paradigm with costs, and rejected alternatives.
- **Languages and formats** (`language-engineering`): any input that is a language (queries, rules, configs, expressions) gets a grammar and parser plan, not regex.
- **Performance model** (`performance-engineering`): hot paths, complexity, expected load, capacity estimate (back-of-envelope with the arithmetic shown), what breaks first at 10×, and the build/runtime configuration (release profile, LTO/PGO/AOT, GC/runtime settings) the targets assume.
- **Security**: trust boundaries, authn/authz, secrets, data protection.
- **Operations**: deploy, config, observability (logs, metrics, traces), runbook-level failure handling.
- **Verification**: how each build step will be seen working (run it, a demo script, a screenshot). Note which parts will deserve tests once the design settles; don't plan a test suite up front.
- A diagram (Mermaid) of components and the main flow.

## Phase 6: Self-grill (`interrogation`, grill-yourself mode)
Ask the 10 hardest questions an expert reviewer would ask about this design. Answer each from the design or fix the design. Bring only the genuinely open ones to the user.

## Phase 7: Write and present
- `docs/design/<kebab-name>.md` with phases 1-5 condensed (target: readable in 10 minutes), linking the decision log.
- A phased build plan: a walking skeleton first (end-to-end, thinnest slice, deployable), then increments, each with a quick way to see it working. Mark which pieces are risky and should be spiked first.

Present a summary: the chosen architecture in a paragraph, the key decisions, the open questions, and the plan. Ask for approval before implementing. When implementing later, `production-bar` applies to every piece, and `course-correction` applies throughout: if implementation evidence contradicts the design, stop and bring a checkpoint to the user rather than bending the code around it.
