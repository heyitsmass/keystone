# Prior-art research and build-vs-adopt

Read this from the `prior-art` skill for ground truth and research. Applies to any new program, module, or architecture.

## Contents
- Step A: Ground-truth the environment
- Step B: Research what exists now
- Step C: Build vs. adopt vs. wrap
- Step D: Pattern selection
- Why memory alone is not enough

## Step A: Ground-truth the environment

Before choosing languages, versions, or APIs, look. Cheap commands beat assumptions:

- Toolchain: `python --version`, `node -v`, `rustc --version`, `dotnet --list-sdks`, `gcc --version`, `go version`, `java -version`.
- Project conventions: manifests and lockfiles (`pyproject.toml`, `package.json`, `Cargo.toml`, `*.csproj`, `go.mod`), CI config, `.editorconfig`, linters, existing directory layout, README/CONTRIBUTING.
- Platform: OS, architecture, container/runtime, cloud target, available services.

Rules:
1. Whatever the project already uses sets the baseline. Follow it unless there is a reason to deviate, and say why.
2. If nothing exists (greenfield), choose the current stable toolchain, not the oldest one that "works everywhere". Use language features appropriate to current stable releases.
3. Never add a compatibility ceiling the user didn't ask for. If you think one might matter (older deployment targets, embedded constraints), ask once or state the assumption and make it easy to change.

## Step B: Research what exists now

Search with the actual tools you have (web search, doc fetchers, package registries, GitHub). Look for:

1. **Libraries/tools in the class.** Query: "<problem class> library <language> <current year>", "best <thing> for <use case>", "alternatives to <thing>".
2. **Standards and specs.** RFCs, ISO/W3C specs, de-facto formats. Implementing to a standard beats inventing a format.
3. **Reference architectures and write-ups.** Engineering blogs, design docs of well-known projects solving the same problem, "how does <established project> do <thing>".
4. **Known pitfalls.** "<thing> gotchas", issue trackers of the leading library, post-mortems.
5. **Currency.** Release date of the latest version, last commit, open-issue health, whether it's deprecated or superseded. Prefer actively maintained options with a clear license.

Record for each serious candidate: name, current version, last release, license, why it fits or doesn't. Three candidates is the target; one is insufficient because you can't compare.

If you can't search, say what you'd verify and which claims are from memory.

## Step C: Build vs. adopt vs. wrap

Default to **adopt** for anything with security, concurrency, parsing, time, crypto, or correctness-subtlety. Default to **build** only for the thin layer that is truly your domain.

| Choose | When |
|---|---|
| Adopt | A mature, maintained library covers ≥80% with acceptable license, size, and performance. |
| Wrap | The library is right but its API is awkward or leaks into your domain: put an interface/port around it so it can be swapped. |
| Build | Nothing fits, the need is small and well-bounded, or the dependency cost (size, risk, lock-in) exceeds the build cost. Justify in one line and add tests. |

Always state the deciding reason. "Faster to write it myself" is a reason that is almost never true over the lifetime of the code.

## Step D: Pattern selection

For module/architecture design, name the patterns you use and why, rather than letting them emerge accidentally. Pick from the problem's forces:

- **Variation in behavior** → Strategy, plugin/registry, dependency injection.
- **Isolating external systems** → Ports & adapters (hexagonal), anti-corruption layer, Repository.
- **Pipelines/ETL** → Pipes & filters, stream processing, backpressure.
- **Cross-cutting concerns** → Middleware/decorator chain, interceptors.
- **State-heavy flows** → State machine, event sourcing/CQRS (only if auditability or replay justify the cost), saga for distributed steps.
- **Failure isolation** → Circuit breaker, bulkhead, timeout budgets, idempotent consumers, outbox pattern.
- **Concurrency** → Actor/message-passing, work-stealing pool, structured concurrency; avoid shared mutable state by default.
- **Object lifecycle/cost** → Pool, flyweight, lazy init, builder.

Also name what you're deliberately *not* doing: rejecting microservices, event sourcing, or a plugin system is a decision worth one line, since over-engineering is also slop.

## Why memory alone is not enough

Training knowledge is stale, uneven, and overweights whatever was popular in a given era. Specific risks: deprecated APIs, superseded libraries, missed newcomers (new runtimes, faster parsers, better ORMs), and outdated "best practice". Treat remembered facts about versions, APIs and rankings as hypotheses to verify when the stakes justify it.
