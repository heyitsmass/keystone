# keystone

Expert-grade engineering judgment for coding agents, sized for solo builders and side projects.

Keystone is a Claude Code plugin: 29 skills (disciplines that load automatically, plus `/keystone:*` commands) and a slop-scanner hook. It pushes the agent to name the problem class before solving it, check what exists now instead of building from memory, pick data structures and parsers deliberately, stream instead of loading everything, put slow work on queues, deliver first and test once the design settles, and stop to ask when the current design is the wrong foundation.

Full documentation: [plugins/keystone/README.md](plugins/keystone/README.md).

## Install

This repo is a plugin marketplace. In Claude Code:

```
/plugin marketplace add heyitsmass/keystone
/plugin install keystone@keystone-marketplace
```

Or from a terminal:

```
claude plugin marketplace add heyitsmass/keystone
claude plugin install keystone@keystone-marketplace
```

Then start a new session and run `/keystone` to see the commands.

Requires `python` on PATH for the scanner hook. Turn the hook off per project with `.keystone/config.json`: `{"scan_on_edit": false}`.

## Layout

```
.claude-plugin/marketplace.json   marketplace manifest
plugins/keystone/                 the plugin
  .claude-plugin/plugin.json
  skills/                         disciplines and commands
  hooks/hooks.json                slop-scanner PostToolUse hook
  scripts/slop_scan.py            the scanner (stdlib only)
  evals/                          test cases for `claude plugin eval`
```

## Evaluation

The `evals/` cases are open-ended hobby-project prompts with traps (regex instead of a parser, building on broken storage, unbounded concurrency, loading huge files into memory). Run them with `claude plugin eval plugins/keystone --allow-tools Write,Edit,Bash --scaffold`. Across four review rounds against plain Claude, keystone never scored lower on any case and won clearly on parser and storage-design judgment calls.

## License

MIT — see [LICENSE](LICENSE).
