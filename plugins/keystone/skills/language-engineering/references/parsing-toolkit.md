# Parsing and language toolkit

## Contents
- Grammar classes and what they imply
- Technique selection
- Tools by ecosystem
- Pratt parsing sketch
- AST and IR design
- Semantic analysis and evaluation
- Error handling
- Performance
- Security

## Grammar classes and what they imply

| Class | Means | Typical tool |
|---|---|---|
| Regular | No nesting; finite automaton suffices | Regex, hand lexer |
| LL(k) | Top-down, decide with k tokens of lookahead | Recursive descent, ANTLR (ALL(*)) |
| LR / LALR | Bottom-up, handles left recursion naturally | yacc/bison, LALRPOP, Menhir, Lark (LALR mode) |
| PEG | Ordered choice, unlimited lookahead, no ambiguity by construction | pest, PEG.js/Peggy, Lark (Earley/PEG-ish), parsimonious |
| Earley / GLR | Any context-free grammar, including ambiguous ones | Lark (Earley), tree-sitter (GLR), Marpa |

Rules of thumb: left recursion is natural in LR and must be rewritten for LL/PEG; PEG's ordered choice hides ambiguity (good and bad); Earley/GLR handle anything at some speed cost.

## Technique selection

| Situation | Technique |
|---|---|
| Arithmetic / boolean / filter expressions | Pratt parser |
| A small language you own, needs excellent errors | Hand-written recursive descent + Pratt for expressions |
| Grammar still changing, prototype quickly | Parser generator or combinators |
| Need incremental parsing, editor integration, many languages | tree-sitter |
| Binary formats | Declarative format specs (Kaitai Struct), `nom`/`binrw`/`construct` |
| Natural-ish ambiguous input | Earley/GLR, then disambiguate in a later pass |
| Templates | An existing engine (Jinja, Handlebars, Liquid, Tera) before writing one |

## Tools by ecosystem

- **Python**: Lark (Earley/LALR, great for DSLs), parsimonious (PEG), pyparsing, ANTLR target, tree-sitter bindings.
- **Rust**: pest (PEG), nom/winnow (combinators, binary + text), chumsky (combinators with error recovery), LALRPOP (LR), logos (fast lexer), tree-sitter.
- **JS/TS**: Peggy (PEG), Chevrotain (LL, fast), Ohm, nearley (Earley), tree-sitter (WASM).
- **C# / .NET**: Superpower, Pidgin, Sprache (combinators), ANTLR C# target, Parlot.
- **Java/Kotlin**: ANTLR, JavaCC, better-parse.
- **C/C++**: re2c (lexer), bison, ANTLR C++ target, PEGTL, tree-sitter.
- **OCaml/Haskell**: Menhir, Megaparsec.

Check each tool's current version and maintenance status (`prior-art`) before adopting.

## Pratt parsing sketch

```
parse_expr(min_bp):
    lhs = parse_prefix(next_token())          # literals, identifiers, unary ops, '(' expr ')'
    loop:
        op = peek()
        (l_bp, r_bp) = infix_binding_power(op) or break
        if l_bp < min_bp: break
        consume(op)
        rhs = parse_expr(r_bp)
        lhs = Binary(op, lhs, rhs)
    return lhs
```
Left-associative: `r_bp = l_bp + 1`. Right-associative: `r_bp = l_bp`. Postfix and mixfix (calls, indexing, ternary) extend the loop.

## AST and IR design

- One sum type per syntactic category (Expr, Stmt, Decl, Pattern, Type), every node with a span.
- Keep the concrete syntax tree (with trivia: comments, whitespace) only if you need formatting or refactoring tools; otherwise build an AST directly.
- Arena-allocate nodes and use indices/IDs in performance-critical compilers; this also makes the tree easy to annotate in side tables.
- IR choices: tree IR for interpreters; three-address code / SSA for optimizing compilers; bytecode for fast interpreters; a query plan (relational algebra) for query languages.
- Classic passes on IR: constant folding/propagation, dead code elimination, CSE, inlining, loop-invariant code motion, strength reduction. Do them on IR, verify semantics with tests.

## Semantic analysis and evaluation

- Name resolution with scoped symbol tables; then type checking/inference (Hindley-Milner for expression languages without subtyping, bidirectional checking otherwise).
- Interpreters: tree-walking first (simple), bytecode VM when profiling says so; compile to the host language's closures as a middle ground.
- Codegen targets: emit source in another language, emit WASM, or use LLVM/Cranelift for native.

## Error handling

- Expected-token sets in messages ("expected `)` or `,` after argument").
- Recovery: panic mode to synchronization tokens; error nodes in the AST so later passes can continue.
- Show the source line with a caret/underline; libraries: ariadne/miette (Rust), rich tracebacks (Python), codespan.

## Performance

- Lex once into a token array; avoid backtracking explosions (PEG memoization/packrat if needed; watch memory).
- Intern identifiers; avoid per-node string allocation.
- For huge inputs, stream or parse incrementally.

## Security

- Limit nesting depth (stack exhaustion), input size and evaluation steps/time.
- Regex inside lexers: avoid catastrophic backtracking (use linear-time engines like RE2/Rust regex for untrusted input).
- Never route untrusted input to `eval`, shell, or SQL without the AST-level guarantees of your own language.
