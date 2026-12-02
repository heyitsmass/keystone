---
name: grammar
description: "Design and build a real parser for a format, query/filter syntax, expression language, config language or DSL. Writes the grammar (EBNF/PEG) first, chooses the parsing technique and tool, defines the AST and phases, implements it with source spans and good error messages, and tests it with golden, round-trip and fuzz tests. Invoke with /keystone:grammar <language or format> [examples or spec path]."
disable-model-invocation: true
argument-hint: "<language/format to parse> [examples or spec]"
---

# /keystone:grammar

Language: $ARGUMENTS

Load `language-engineering` (read `${CLAUDE_PLUGIN_ROOT}/skills/language-engineering/references/parsing-toolkit.md` in full), plus `prior-art` for tool selection.

## Steps

1. **Collect the language.** Read any spec, examples, existing ad-hoc parsing code, and the call sites that consume the parsed result. If it's a known format, stop and recommend the existing parser (with version check); only continue if none fits.
2. **Write the grammar** in EBNF or PEG: tokens (lexical grammar) and syntax. Mark precedence and associativity, comments, whitespace, escapes, and reserved words. Include 10-20 representative valid inputs and 5-10 invalid ones with the error you'd want to show for each.
3. **Interrogate ambiguity.** Find ambiguous constructs (dangling else, operator precedence, keyword vs identifier, nested quoting) and resolve each explicitly. Ask the user about genuine language-design choices (with your recommendation); decide technical ones yourself.
4. **Choose the technique and tool** from the toolkit tables based on grammar class, error-quality needs, performance, ecosystem and maintenance status. State the choice and one rejected alternative.
5. **Design the pipeline**: lexer → parser → AST (typed node kinds with spans) → semantic checks → evaluation/lowering. Define the AST types before writing the parser.
6. **Implement**: grammar kept in the repo as a file or doc comment, parser, AST, pretty-printer if useful, error reporting with line:column and expected tokens, recovery so multiple errors are reported, and limits (input size, nesting depth, evaluation budget) for untrusted input.
7. **Check, then test when settled**: while the language is still changing, keep a small file of example inputs and expected outputs/errors and run it. Once the grammar is stable, add golden tests (input → AST, input → errors), round-trip tests if there's a printer, property/fuzz tests asserting no crash or hang, and migration tests that compare the new parser against any old ad-hoc one on real inputs (report differences; they're often old bugs).
8. **Replace the old parsing** at call sites if there was one (ask first if it changes behavior), and report: grammar location, technique and why, test results, known limitations.
