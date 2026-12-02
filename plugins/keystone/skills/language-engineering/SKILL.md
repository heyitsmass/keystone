---
name: language-engineering
description: "Treat structured text and mini-languages as languages: write a real grammar and parser instead of regexes and string splitting, design ASTs and intermediate representations, interpreters, evaluators and code generators, and know when a DSL or a parser generator is the right tool. Use whenever input has nesting, precedence, quoting/escaping, or a specification (config formats, query/filter languages, expressions, templates, log or protocol formats, file formats, markup, command languages, rules engines); when you are about to parse anything non-trivial with regex or split(); when building linters, formatters, transpilers, code generators or editor tooling; and when users need a domain-specific language."
---

# Language engineering

If the input has nesting, precedence, escaping, or a spec, it is a language, and it deserves a grammar. Regex-and-split parsers work on the examples and then fail on the first quoted comma, nested parenthesis or escaped delimiter. The fix is rarely hard; it's just a different frame.

Read `references/parsing-toolkit.md` for the technique and tool selection tables, AST/IR design, error recovery and testing.

## Decide the approach

1. **Is there an existing format and parser?** JSON, YAML, TOML, CSV, XML, INI, SQL dialects, Markdown, HTTP headers, URLs, cron, semver, ISO dates, regex itself: use the real parser. Done.
2. **Is it a new or custom language?** Write the grammar first, in a notation (EBNF/PEG) in the design doc or the source. A grammar is a spec, a test oracle, and documentation in one.
3. **Pick the implementation technique** from the grammar's shape:
   - Tiny, flat tokens → a hand-written lexer may be all you need.
   - Expressions with precedence → **Pratt parsing** (precedence climbing). Short, fast, extensible.
   - Small-to-medium language you own, with good errors → **hand-written recursive descent** (most production compilers do this).
   - Grammar likely to evolve, or many grammars → **parser generator / combinators**: Lark, ANTLR, tree-sitter, pest, nom/winnow/chumsky, LALRPOP, Menhir, Parsimmon/Ohm, Sprache/Pidgin, Superpower.
   - Editor tooling, incremental re-parse, syntax highlighting → **tree-sitter**.
4. **Separate the phases**: lexer → parser → AST → semantic analysis (name resolution, types, validation) → evaluation or lowering to an IR → backend (interpreter, codegen, query plan). Each phase is testable on its own.

## Design rules

- **Spans everywhere.** Every token and AST node carries its source location; errors point at line:column with context.
- **Errors are a feature.** Report what was expected, recover at synchronization points (statement ends, closing brackets) to report several errors per run, and never crash on bad input.
- **Typed AST.** Sum types (enums, sealed classes, discriminated unions) for node kinds; exhaustive matching in each pass.
- **Don't evaluate while parsing** except for the most trivial calculators. Parsing builds the tree; later passes give it meaning.
- **Lower to an IR** when there's optimization or multiple backends: constant folding, dead code elimination and common subexpression elimination happen on IR, not text.
- **Never `eval`** user input in the host language as a shortcut for a DSL. Build an interpreter over the AST with explicit capabilities.
- **Bound everything**: input size, nesting depth, evaluation steps or time for untrusted input.

## Testing

While the language is still being shaped, a file of examples you run is enough. Once it's stable (or input is untrusted), add:

- Golden tests: input → AST (pretty-printed) and input → error messages.
- Round-trip: `parse(print(ast)) == ast` when a printer/formatter exists.
- Property-based and **fuzz testing** of the parser (atheris, cargo-fuzz, libFuzzer, Jazzer, fast-check): it must never crash or hang.
- Conformance: if a spec exists, run its test suite.

## Output

For a design: the grammar (EBNF/PEG), the chosen technique and why, AST node types, phase pipeline, error strategy, and what to test once it's stable. For code: the grammar in a comment or file, the lexer/parser/AST, error messages with spans, and a runnable examples file (tests above once the language settles).
