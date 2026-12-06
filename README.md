# keystone

Expert-grade engineering judgment for coding agents, sized for solo builders and side projects.

Keystone is a Claude Code plugin: 31 skills (disciplines that load automatically, plus `/keystone:*` commands) and hooks: a slop scanner, a completion-ledger gate and session guards. It pushes the agent to name the problem class before solving it, check what exists now instead of building from memory, pick data structures and parsers deliberately, stream instead of loading everything, put slow work on queues, deliver first and test once the design settles, finish everything that was asked instead of stopping with a to-do list, and stop to ask when the current design is the wrong foundation.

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

### Session guards

`scripts/keystone_hook.py` runs on `SessionStart`, `PostToolUse` and `PostToolUseFailure` (one Python process per event, which also runs the scanner) and adds short notes to the agent's context:

- **Ledger reminder**: after compaction or a resume, the request line and up to 15 open rows of `.keystone/ledger.md`, with a reminder to keep building until every row is done or truly blocked and to hand large remaining work to subagents. On a fresh start only when the ledger changed in the last 24 hours. Nothing when there's no ledger or every row is closed.
- **Context reminder**: once per session, and again after each compaction, when the context passes 70% of the model's window: don't rush or wrap up because of it (and, when the ledger has open rows, that compaction keeps it).
- **Loop guard**: when the same Bash command fails the same way three times, or the same failure follows three rounds of edits to one file: stop retrying variations, find the root cause, or run a course-correction checkpoint.

Settings in `.keystone/config.json`, with their defaults: `"ledger_reminder": true`, `"ledger_reminder_hours": 24` (the fresh-start window), `"context_reminder": true`, `"context_reminder_pct": 70`, `"context_limit"` (the window in tokens; by default from the model id: 1M for `[1m]` and the 1M models, otherwise 200K; `KEYSTONE_CONTEXT_LIMIT` in the environment also works), `"loop_guard": true`. Their bookkeeping goes in `.keystone/hook-state.json` (git-ignored) when the project already has a `.keystone/` folder; otherwise in a per-user cache folder (`%LOCALAPPDATA%\keystone`, `~/Library/Caches/keystone`, or `$XDG_CACHE_HOME/keystone`, which defaults to `~/.cache/keystone`). The guards never create `.keystone/` themselves.

## OpenCode

Keystone also runs in [OpenCode](https://opencode.ai). On Linux and macOS, install it with one line (needs Python 3.10+, curl or wget, and tar; no git):

```
curl -fsSL https://keystone.heyitsmass.dev/install | bash                           # every project: ~/.config/opencode
curl -fsSL https://keystone.heyitsmass.dev/install | bash -s -- --project ~/my-app   # one project: ~/my-app/.opencode
curl -fsSL https://keystone.heyitsmass.dev/install | bash -s -- --uninstall         # remove it (add --project if you used it)
curl -fsSL https://keystone.heyitsmass.dev/install/COMMIT_SHA | bash                # pin a tag, branch or commit
```

It downloads the repo into a temp folder, runs `opencode/install.py` with your arguments (so `--dry-run` and `--force` below work too) and deletes the download. Re-run the same line to update.

Or, on any OS including Windows, clone the repo and run the installer (Python 3.10+, no dependencies; `python` instead of `python3` on Windows):

```
git clone https://github.com/heyitsmass/keystone
cd keystone
python3 opencode/install.py                      # every project: ~/.config/opencode
python3 opencode/install.py --project ~/my-app   # one project: ~/my-app/.opencode
```

Both OpenCode 1.x and 2.x are supported: the installer checks `opencode --version` and installs the matching plugins (2.x if it can't tell; `--opencode-version 1` or `2` overrides), so re-run it after upgrading OpenCode.

Restart OpenCode and type `/keystone`. The installer builds the OpenCode version from `plugins/keystone`, so there's one source of truth:

- disciplines become OpenCode skills, loaded with the `skill` tool;
- commands become `/keystone/<name>`, so `/keystone:shape` is `/keystone/shape` (`/keystone` is still the menu);
- the scanner hook becomes a small OpenCode plugin that adds its findings to the result of each edit, same text as in Claude Code;
- the ledger gate becomes a plugin that, when a session goes idle with open ledger rows, sends the same reason back as the next prompt (OpenCode 1.x's one-shot `opencode run` exits before it could);
- the session guards become a plugin that adds the loop-guard and context notes to tool results, and on compaction puts the open ledger rows into OpenCode's compaction prompt and the reminder on the next tool result (OpenCode has no resume event, so there's no resume reminder).

With a clone, re-run it after a `git pull` to update. `--uninstall` (plus the same `--project`, if you used one) removes exactly what it installed, and `--dry-run` shows what it would do. It won't overwrite a skill or command of yours with the same name unless you pass `--force`.

## Layout

```
.claude-plugin/marketplace.json   marketplace manifest
plugins/keystone/                 the plugin
  .claude-plugin/plugin.json
  skills/                         disciplines and commands
  hooks/hooks.json                session guards and scanner (SessionStart, PostToolUse, PostToolUseFailure), ledger-gate Stop hook
  scripts/                        slop_scan.py, ledger_gate.py and keystone_hook.py (stdlib only)
  evals/                          test cases for `claude plugin eval`
opencode/                         OpenCode installer, generated from the plugin
install.sh                        one-line OpenCode installer for Linux/macOS (runs opencode/install.py)
cloudflare/                       Worker serving keystone.heyitsmass.dev/install (deploy: cd cloudflare && npx wrangler deploy)
```

## Evaluation

The `evals/` cases are open-ended hobby-project prompts with traps (regex instead of a parser, building on broken storage, unbounded concurrency, loading huge files into memory). Run them with `claude plugin eval plugins/keystone --allow-tools Write,Edit,Bash --scaffold`. Across four review rounds against plain Claude, keystone never scored lower on any case and won clearly on parser and storage-design judgment calls.

## License

MIT — see [LICENSE](LICENSE).
