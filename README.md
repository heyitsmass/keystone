# keystone

Expert-grade engineering judgment for coding agents, sized for solo builders and side projects.

Keystone is a Claude Code plugin: 31 skills (disciplines that load automatically, plus `/keystone:*` commands) and two hooks, a slop scanner and a completion-ledger gate. It pushes the agent to name the problem class before solving it, check what exists now instead of building from memory, pick data structures and parsers deliberately, stream instead of loading everything, put slow work on queues, deliver first and test once the design settles, finish everything that was asked instead of stopping with a to-do list, and stop to ask when the current design is the wrong foundation.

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

Requires `python` on PATH for the hooks. Turn the scanner hook off per project with `.keystone/config.json`: `{"scan_on_edit": false}`.

The ledger gate is a `Stop` hook that keeps "finish everything" deterministic: while `.keystone/ledger.md` (the completion ledger the agent keeps for a request) has open rows, the agent can't end its turn, and is told which rows are open and that a row only closes as done with evidence, blocked on something only you can supply, or out of scope because you said so. It only activates when that file was written during the current session, and it gives up after three blocked stops with the ledger unchanged. Turn it off with `{"ledger_gate": false}` in the same `.keystone/config.json`.

## OpenCode

Keystone also runs in [OpenCode](https://opencode.ai). Clone the repo and run the installer (Python 3.10+, no dependencies; `python` instead of `python3` on Windows):

```
git clone https://github.com/heyitsmass/keystone
cd keystone
python3 opencode/install.py                      # every project: ~/.config/opencode
python3 opencode/install.py --project ~/my-app   # one project: ~/my-app/.opencode
```

Restart OpenCode and type `/keystone`. The installer builds the OpenCode version from `plugins/keystone`, so there's one source of truth:

- disciplines become OpenCode skills, loaded with the `skill` tool;
- commands become `/keystone/<name>`, so `/keystone:shape` is `/keystone/shape` (`/keystone` is still the menu);
- the scanner hook becomes a small OpenCode plugin that adds its findings to the result of each edit, same text as in Claude Code;
- the ledger gate becomes a plugin that, when a session goes idle with open ledger rows, sends the same reason back as the next prompt (in the TUI or server; one-shot `opencode run` exits before it could).

Re-run it after a `git pull` to update. `--uninstall` (plus the same `--project`, if you used one) removes exactly what it installed, and `--dry-run` shows what it would do. It won't overwrite a skill or command of yours with the same name unless you pass `--force`.

## Layout

```
.claude-plugin/marketplace.json   marketplace manifest
plugins/keystone/                 the plugin
  .claude-plugin/plugin.json
  skills/                         disciplines and commands
  hooks/hooks.json                slop-scanner PostToolUse hook, ledger-gate Stop hook
  scripts/                        slop_scan.py and ledger_gate.py (stdlib only)
  evals/                          test cases for `claude plugin eval`
opencode/                         OpenCode installer, generated from the plugin
```

## Evaluation

The `evals/` cases are open-ended hobby-project prompts with traps (regex instead of a parser, building on broken storage, unbounded concurrency, loading huge files into memory). Run them with `claude plugin eval plugins/keystone --allow-tools Write,Edit,Bash --scaffold`. Across four review rounds against plain Claude, keystone never scored lower on any case and won clearly on parser and storage-design judgment calls.

## License

MIT — see [LICENSE](LICENSE).
