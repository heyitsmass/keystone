# Language leverage: write for the language as it is now

Models over-produce idioms from older language versions because training data is full of them. Check the project's real version first (manifest, toolchain file, `--version`), then prefer the constructs below when they fit. Verify availability against the version in use; when unsure, check the official "what's new" page.

## Contents
- Python
- TypeScript / JavaScript
- C#
- C++
- Rust
- Java / Kotlin
- Go
- General principles

## Python (3.10+ unless noted)
- `match` statements for structural dispatch over shapes/ASTs.
- Typing: `X | Y`, PEP 695 generics (`def f[T](x: T) -> T`, `type Alias = ...`, 3.12+), `Self`, `TypedDict`, `Protocol`, `@override` (3.12+), `ParamSpec`; run a type checker (mypy/pyright).
- `@dataclass(slots=True, frozen=True, kw_only=True)` or `attrs`/Pydantic for data; `enum.StrEnum`.
- `asyncio.TaskGroup` and `asyncio.timeout` (3.11+) for structured concurrency.
- `itertools.batched` (3.12+), `pairwise`, `functools.cache`, `contextlib.chdir`, `tomllib` (3.11+).
- Exception groups and `except*` for concurrent failures; `add_note` for context.
- `pathlib` over `os.path`; f-string debugging `f"{x=}"`.

## TypeScript / JavaScript
- `strict` mode on; discriminated unions + exhaustive `switch` with `never`; `satisfies`; `as const`; template literal types; branded types for IDs.
- `using` / `await using` for resource disposal (TS 5.2+ with runtime support).
- Native ESM, top-level `await`, `structuredClone`, `Array.prototype.at`, `Object.groupBy`, `findLast`, `toSorted`/`toReversed` (non-mutating), `AbortController` for cancellation.
- Schema validation at boundaries (zod/valibot) generating types instead of duplicating them.

## C#
- Records and `with`; `required` and `init` members; primary constructors; pattern matching (property, list, relational patterns); switch expressions.
- `Span<T>`, `ReadOnlySpan<T>`, `Memory<T>`, collection expressions, `ref struct`, `stackalloc`.
- Nullable reference types enabled; `IAsyncEnumerable`; `System.Threading.Channels`; source generators (JSON, Regex, logging, DI).
- Generic math (`INumber<T>`), `static abstract` interface members.

## C++ (20/23)
- Concepts instead of SFINAE; ranges and views; `std::span`, `std::string_view`; `std::format`/`std::print`; `std::expected` for errors; `constexpr`/`consteval` everywhere possible; designated initializers; `<=>`.
- Modules where the toolchain supports them; coroutines for async; `std::jthread` + stop tokens.
- RAII and smart pointers; no raw `new`/`delete` in application code.

## Rust
- Iterator adapters over index loops; `let-else`; `if let` chains where stable; `impl Trait` in arguments/returns; GATs; const generics; `async fn` in traits.
- Error handling with `thiserror` (libraries) / `anyhow` or `eyre` (apps); `?` everywhere.
- Newtypes for domain IDs; `#[must_use]`; enums for state machines; `#[non_exhaustive]` for public enums.

## Java / Kotlin
- Java: records, sealed interfaces, pattern matching for `switch` and `instanceof`, record patterns, text blocks, virtual threads, `var`, `SequencedCollection`.
- Kotlin: sealed classes, data classes, coroutines with structured concurrency, `value class`, `Result`, context-oriented APIs.

## Go
- Generics where they remove duplication (not everywhere); `errors.Is/As` and `%w` wrapping; `context.Context` for cancellation; `log/slog` structured logging; `slices`/`maps` packages; range-over-func iterators in recent versions; `min`/`max` builtins.

## General principles
- Encode invariants in types (newtypes, enums, non-nullable) so invalid states don't compile.
- Prefer structured concurrency over fire-and-forget tasks.
- Prefer exhaustiveness-checked dispatch (match/switch on sealed/discriminated types) over if-chains on strings.
- Use the language's resource-management construct (`with`, `using`, RAII, `defer`) for every resource.
- Let tooling enforce it: linters (ruff, clippy, eslint, analyzers), formatters, type checkers in CI.
