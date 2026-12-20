# flowstack

Seth's personal [Claude Code plugin marketplace](https://code.claude.com/docs/en/plugins/create-marketplace). The marketplace is named `flowstack`, so you add `sethtjf/flowstack` and install `<plugin>@flowstack`. Each plugin does one job, and each skill lives in exactly one plugin. `code` and `work` run tasks in their two domains, mirroring how Claude and ChatGPT keep code and work as separate areas of their apps. `think` and `write` are domain-neutral and pair with either: `think` frames, decides, summarizes, and reflects, and `write` holds Seth's style and the method for longer pieces. `ui` enforces Seth's UI designs in code through oxlint rules rather than prompts.

## Install

Add the marketplace once, then install plugins from it:

```bash
claude plugin marketplace add sethtjf/flowstack
```

```bash
claude plugin install <plugin>@flowstack
```

On Claude Code 2.1.275 or later, one command inside a session does both:

```
/plugin install <plugin> --marketplace sethtjf/flowstack
```

## Plugins

| Plugin | Job | Slash commands |
| :- | :- | :- |
| [`code`](plugins/code) | Run code work: board epics, round up PRs, issues, and agent sessions into one land-and-launch plan, deliver an item locally, parallelize sequential async calls on hot paths, and audit MCP servers you build. Pairs with [pstack](https://github.com/cursor/plugins/tree/main/pstack) for building and verifying code. | `/code:epics`, `/code:roundup`, `/code:deliver`, `/code:parallelize`, `/code:mcp-audit` |
| [`work`](plugins/work) | Run knowledge work: set up a task tool of your choice, turn Slack, email, calendar, and meeting notes into action items, delegate them to cloud sessions or a local worker, and sign off on every outward send. | `/work:setup`, `/work:intake`, `/work:roundup`, `/work:projects`, `/work:deliver`, `/work:review` |
| [`think`](plugins/think) | Think around a task: make the ask more ambitious, reframe the problem or design, settle open questions with a recommended option, get a TLDR, and introspect on past sessions to improve your setup. | `/think:ambition`, `/think:reframe`, `/think:decide`, `/think:tldr`, `/think:introspect` |
| [`write`](plugins/write) | Write in Seth's style: the style rules for every reply and draft, and a method for website copy, decks, and narrative. | `/write:style`, `/write:write` |
| [`ui`](plugins/ui) | Enforce UI designs with deterministic checks: oxlint rules for token colors, spacing and radius scales, z-index layers, arbitrary values, and design-system components, derived from a repo's own usage, plus a hook that lints every UI file Claude edits. | `/ui:capture`, `/ui:enforce` |

A typical setup is `code` or `work` (or both) plus `think` and `write`, and `ui` for repos with a front end.

Plugin skills run as `/<plugin-name>:<skill-name>`.

## Update

Pull the latest marketplace listing and any plugin whose `version` changed:

```bash
claude plugin marketplace update flowstack
```

Auto-update is off by default for third-party marketplaces. Turn it on in `/plugin` under **Marketplaces**, select `flowstack`, then **Enable auto-update**.

## ChatGPT and Codex

The same plugins install in OpenAI's Codex (CLI, IDE, and desktop app) and the ChatGPT desktop app, from the same `skills/` folders. OpenAI reads `.agents/plugins/marketplace.json` and each plugin's root `plugin.json`, in the portable [Agent Plugins format](https://developers.openai.com/plugins/build/plugins.md). Both are generated from the `.claude-plugin/` manifests by `scripts/build-openai.py`, so never edit them by hand. Add the marketplace:

```bash
codex plugin marketplace add sethtjf/flowstack
```

Then install `code`, `work`, `think`, `write`, or `ui` from the plugin directory in Codex or the ChatGPT desktop app, and restart the desktop app to pick up changes. To share a plugin with a ChatGPT workspace, a workspace admin publishes it from ChatGPT Plugins, Personal tab ([docs](https://developers.openai.com/codex/plugins/build.md)). In Codex a skill runs as `$<skill>` and in ChatGPT as `@<skill>`, not `/<plugin>:<skill>`. `work` sets `setup` as its onboarding skill, so ChatGPT and Codex run it after install.

Not everything carries over:

| Claude feature | On ChatGPT and Codex |
| :- | :- |
| Subagents in `agents/` (`implementer`, `test-runner`, `worker`, `checker`) | No plugin equivalent; the folders are ignored. `/code:deliver` and `/work:deliver` delegate to them, so expect the model to do that work inline. Untested. |
| `AskUserQuestion` in `ambition`, `decide`, `style`, and `write` | Not available. Each skill already falls back to numbered options with the recommended one first. |
| `~/.claude/` paths | `/think:introspect` reads Claude Code session history in `~/.claude/projects/`, which Codex does not write, so it finds nothing to review there. `work` falls back from `~/.claude/WORK.md` to `$WORK_MD` or `./WORK.md`. |
| Scripts in skills (`/write:write`'s optional `scripts/lint.py`, `mcp-audit`'s scorers) | Run only where the agent has a shell and python3, as in Codex. `lint.py` also needs SlopSift or Vale installed locally and reports them as missing otherwise. Untested in ChatGPT. |
| MCP servers | No plugin bundles one today, so nothing to translate. A future bundled server needs a root `mcp.json` with a transport `type`, and public listing needs a remote HTTPS endpoint. |
| Hooks | `ui` ships a `PostToolUse` hook that lints edited files. OpenAI runs plugin hooks only for manual installs in the Codex desktop app, so elsewhere run `/ui:enforce` or the repo's own `oxlint` in CI. |

## Using a skill without the plugin

Each `plugins/<name>/skills/<skill>/` folder is also a standalone [Agent Skill](https://agentskills.io/specification). Copy it into `~/.claude/skills/` to use it in Claude Code without installing the plugin, or into any agent that supports the Agent Skills format. Outside a plugin the skill runs as `/<skill>` with no plugin prefix.

## Repo layout

```
.claude-plugin/marketplace.json   marketplace manifest (name: flowstack)
.agents/plugins/marketplace.json  ChatGPT and Codex marketplace (generated)
plugins/code, work                domain plugins: run code work and knowledge work
plugins/think, write              domain-neutral plugins: framing and reflection, writing
plugins/ui                        design enforcement; oxlint-plugin-ui/ holds the lint rules package
plugins/*/plugin.json             OpenAI manifest per plugin (generated)
scripts/build-openai.py           writes the OpenAI manifests from the .claude-plugin ones
scripts/validate.sh               validation, also run in CI; fails if a skill is copied into a second plugin or an OpenAI manifest drifts
.github/workflows/validate.yml    runs validate.sh on push and PRs
```

Every skill has one home, so edit it where it lives. Upgrading from older plugin names? See [Migrating from older plugins](#migrating-from-older-plugins). To add or update a plugin, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Migrating from older plugins

**From `reflect` and the shared skills (December 2026).** `ambition`, `decide`, `style`, `tldr`, and `write` no longer ship inside both `code` and `work`, `reframe` left `code`, and `reflect` is gone. Install the two new plugins and remove `reflect`:

```bash
claude plugin marketplace update flowstack
claude plugin install think@flowstack
claude plugin install write@flowstack
claude plugin uninstall reflect@flowstack
```

| Old command | New command |
| :- | :- |
| `/code:ambition`, `/work:ambition` | `/think:ambition` |
| `/code:decide`, `/work:decide` | `/think:decide` |
| `/code:tldr`, `/work:tldr` | `/think:tldr` |
| `/code:reframe` | `/think:reframe` |
| `/reflect:introspect` | `/think:introspect` |
| `/code:style`, `/work:style` | `/write:style` |
| `/code:write`, `/work:write` | `/write:write` |

**From the `sethtjf` marketplace (November 2026).** The marketplace was renamed from `sethtjf` to `flowstack` (repo `sethtjf/flowstack`, formerly `sethtjf/plugins`). Remove the old marketplace, which also removes every plugin installed from it (`writing`, `thinking`, `workflow`, `mcp-servers`, `flow`), then add `sethtjf/flowstack` and install as above. If you added the short-lived `flow` marketplace, remove it too: `claude plugin marketplace remove flow`. Replace any `@sethtjf` keys in `settings.json` (`enabledPlugins`) and dotfiles.

| Old command | New command |
| :- | :- |
| `/writing:style` | `/write:style` |
| `/writing:open-questions` | `/think:decide` |
| `/thinking:ambition` | `/think:ambition` |
| `/thinking:introspect` | `/think:introspect` |
| `/workflow:roundup` | `/code:roundup` |
| `/workflow:epics` | `/code:epics` |
| `/workflow:deliver` | `/code:deliver` |
| `/mcp-servers:audit` | `/code:mcp-audit` |

## License

[MIT](LICENSE). Each plugin declares its own `license` in `plugin.json`.
