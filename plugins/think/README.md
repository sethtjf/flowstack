# think

Skills for the thinking around a task rather than the task itself: framing it before you start, settling what is undecided, summarizing where it stands, and looking back across sessions to improve how you work. They are domain-neutral, so they pair with [`code`](../code) or [`work`](../work).

## Skills

| Skill | Command | Use when |
| :- | :- | :- |
| `ambition` | `/think:ambition` | "Make this more ambitious", "What would a world-class version look like?" |
| `reframe` | `/think:reframe [lens]` | "Think abstractly about this", "Reduce to constraints and rebuild from zero", "What would a principal architect rewrite?", "What test breaks this design?", "What abstraction makes this disappear?" |
| `decide` | `/think:decide` | "Clear the open questions" in a spec, plan, or PR |
| `tldr` | `/think:tldr` | "TLDR", "Catch me up", "Zoom out", "Remind me why this matters" |
| `introspect` | `/think:introspect` | "Look back over my sessions", "What patterns do you see?", a retrospective |

Rough order of use: `ambition` sets the size of the ask, `reframe` the shape of the solution, `decide` clears what is still open, `tldr` reports where it landed, and `introspect` looks back across many sessions.

### Frame

**`ambition`** restates the literal ask, climbs the outcome ladder (understand, decide, replace the process), answers the depth questions (expert gap, rawest input, real instruments, outside judge), and assembles a crew of disciplines with methods, not personas. It returns one rewritten prompt, what the bigger version gives up, and the access it still needs, then asks which version to run. Based on Felix Rieseberg, ["How to be more ambitious: A tutorial for humans with models"](https://felixrieseberg.com/how-to-be-more-ambitious-a-tutorial-for-humans-with-models/) (13 Oct 2026). It skips the speed axis by default; edit its axes table to change that.

**`reframe`** questions the shape of a task before any code is written, through five lenses: `abstract` names the general problem class and its known solutions, `zero` splits constraints into hard (with a source) and soft and rebuilds from the hard ones, `architect` ranks up to five structural changes to make before line one, `break` writes one runnable test most likely to fail on day one, and `dissolve` looks for an existing tool, generalization, inversion, or deletion that removes the task. Name a lens to run only that one; with none it runs all five in order and returns one recommended reframing, what it gives up, and a choice between it and the original plan. It reads the code first, and keeping the original plan is a valid result. Where `ambition` changes the size of the ask, `reframe` changes the shape of the solution. The lenses come from five prompts posted by @Wyrmfalls on X (6 Nov 2026).

### Decide

**`decide`** turns a set of open questions into recorded decisions. It answers what the evidence settles, defaults what does not matter, asks the rest through the ask-user tool with one recommended option each, and ends with a table of every question, its resolution, and whether the answer came from you, the code, or a default. In Claude Code it asks through `AskUserQuestion`, up to 4 independent questions per call; with no multiple-choice tool it writes numbered options with the recommended one first. It applies rule 4 of `style` (in the [`write`](../write) plugin), so change both together.

### Summarize

**`tldr`** zooms out on a session, topic, artifact, or time span and writes a summary that fits in under a minute of reading. It has two modes. Recap gives a one-line TLDR, then Done, Open, and Next, with outcomes rather than steps and a link for each. Why gives the stake: the problem, who feels it, what depends on it, and where it stands. It picks the mode from the ask without asking, reads the PR, branch, or doc before summarizing one, caps each list at five items and the whole TLDR at about 150 words, and marks anything unverified. It applies the `style` rules from the [`write`](../write) plugin, so a change to `style` rules 2, 3, 6, 10, or 16 may need a matching change here.

### Reflect

**`introspect`** finds your history (past-chat tools, Claude Code cloud sessions, a claude.ai export, or local transcripts), shows 6 to 10 patterns with counts and quotes, and runs 3 to 5 interview rounds until you agree with a one-sentence target. It then extracts principles, a problem list, or a written retrospective. History sources are listed in priority order in its Step 1. Unlike pstack's `/reflect`, which tunes the agent, it is about you.

`ambition` started as the claude.ai account skill `ambition-pass`; keep both copies in sync.

## Install

```bash
claude plugin marketplace add sethtjf/flowstack
```

```bash
claude plugin install think@flowstack
```

**Skill only:** copy any `skills/<skill>/` folder into `~/.claude/skills/`, `.claude/skills/`, or any agent that supports the [Agent Skills](https://agentskills.io/specification) format. Outside the plugin it runs as `/<skill>`.
