# write

Writing in Seth's style. `style` is the rulebook for every reply and draft; `write` is the method for longer pieces (website copy, decks, and narrative) and defers to `style` on sentence-level rules.

## Skills

| Skill | Command | Use when |
| :- | :- | :- |
| `style` | `/write:style` | Writing or reviewing prose in Seth's style |
| `write` | `/write:write [copy\|deck\|narrative]` | Website copy, a deck or its titles and notes, a memo or essay, or a narrow edit to any of them |

**`style`** holds Seth's 30 writing rules (response format, punctuation, voice, structure, precision, code, pushback) and a draft-review procedure that lists each change by rule number. The same rules run as an always-on claude.ai personal preference; the skill is for agents that load skills. Rule 15 names the reader's field (legal technology). Rule numbers are referenced by the review procedure, so renumber both together. Where pstack's `unslop` or `technical-writing` conflict with it, `style` wins.

**`write`** composes and edits substantive writing in three modes: `copy` (web pages, headlines, CTAs), `deck` (storyline, assertion titles, evidence, speaker notes), and `narrative` (memos, essays, reports). It picks the mode from the first argument or the request, and separates a new draft, a substantial revision, and a narrow edit, so a headline edit stays a headline edit. It reads product context, brand guidance, sources, and voice samples before asking anything, never invents statistics, testimonials, customers, or results (gaps are marked `[NEED: ...]`), and runs a fact check that every supported fact, distinction, and hedge survived the edit. Drafting never publishes, sends, shares, or deploys. `style` stays authoritative for sentence-level rules and Seth's voice; `write` supplies composition and editing method and does not restate them, and text in a brand's or author's voice follows their guide. An optional `scripts/lint.py` runs a locally installed SlopSift or Vale, never downloads anything, lints `.pptx` slide copy and speaker notes separately, and normalizes findings to file, location, tool, rule, severity, and message with the original diagnostic kept. Methods are adapted from Corey Haines, Dreambase, Softaworks, Blader's Humanizer, SlopSift, and Vale, all MIT. Pinned revisions and attribution are in [`skills/write/references/UPSTREAM.md`](skills/write/references/UPSTREAM.md). A change to `style` rules 4, 6, 13, 20, or 25 may need a matching change in `write`.

## Install

```bash
claude plugin marketplace add sethtjf/flowstack
```

```bash
claude plugin install write@flowstack
```

**Skill only:** copy any `skills/<skill>/` folder into `~/.claude/skills/`, `.claude/skills/`, or any agent that supports the [Agent Skills](https://agentskills.io/specification) format. Outside the plugin it runs as `/<skill>`.
