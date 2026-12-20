# ui

Enforce Seth's UI designs with deterministic checks instead of model judgment. Each design rule that can be stated as a pattern over class strings or JSX is an [oxlint](https://oxc.rs/docs/guide/usage/linter/js-plugins) rule in [`oxlint-plugin-ui`](oxlint-plugin-ui). It runs in milliseconds and costs no tokens, so the same rules run in the editor, in a Claude hook, and in CI. Skills only measure a repo's design and fix what the rules flag. Craft knowledge stays in the `emil` and `design` plugins, which `enforce` calls when they are installed.

## Skills

| Skill | Command | Use when |
| :- | :- | :- |
| `capture` | `/ui:capture [path]` | "Lock down the design in this repo", "Set up design lint rules" |
| `enforce` | `/ui:enforce [path or --changed]` | "Check this UI diff against the design", "Fix the design violations" |

**`capture`** runs `skills/capture/scripts/capture.py`, which counts the spacing steps, radius sizes, z-index layers, palette colors, raw colors, and arbitrary values a repo already uses, reads Tailwind v4 `@theme` blocks, and finds shadcn-style components in `components/ui/`. Values used at least 3 times, or defined in the theme, become the allowed scale. The rest are listed with file and line, and you decide whether each joins the scale or is a violation. It then writes the rules into `.oxlintrc.json`.

**`enforce`** runs `skills/enforce/scripts/lint.py` on changed files or a path, fixes every violation without disabling rules, then reviews only what lint can't check (hierarchy, states, empty and error screens). A review finding that keeps recurring becomes a proposed new lint rule, so the judgment layer shrinks over time.

## Hook

`hooks/hooks.json` adds a `PostToolUse` hook on `Write`, `Edit`, and `MultiEdit`. It runs `lint.py --hook` on the edited JS or TS file and, on violations, returns them to Claude with exit code 2 so they are fixed before the next step. It does nothing when the repo's `.oxlintrc.json` enables no `ui/` rule or oxlint is not installed, so installing the plugin never blocks other repos.

## Rules

| Rule | Flags | Options |
| :- | :- | :- |
| `ui/no-raw-color` | Hex, `rgb()`, `hsl()`, `oklch()` and similar in classes or `style`, and default Tailwind palette classes such as `text-blue-600` | `allow`, `allowPatterns`, `allowPalette` |
| `ui/no-arbitrary-value` | Arbitrary values and properties such as `p-[13px]`, `bg-(--brand)`, `[mask-type:alpha]` | `allow`, `allowPatterns` |
| `ui/spacing-scale` | Padding, margin, gap, and space steps outside the scale | `steps` (required) |
| `ui/radius-scale` | `rounded-*` sizes outside the scale; bare `rounded` is `DEFAULT` | `allow` (required) |
| `ui/z-index-scale` | `z-*` classes and `zIndex` values outside the allowed layers | `allow` (required) |
| `ui/prefer-component` | Raw elements such as `<button>` where the design system has a component | `components` (required), `ignore` |

Class strings are read from `className` and `class` attributes and from `cn`, `clsx`, `cx`, `cva`, `tv`, `twMerge`, `twJoin`, and `classNames` calls; `attributes` and `callees` override those lists. Example config and limits are in the [package README](oxlint-plugin-ui/README.md).

## Install

```bash
claude plugin marketplace add sethtjf/flowstack
```

```bash
claude plugin install ui@flowstack
```

In each repo, `/ui:capture` adds `oxlint` and the rules package as dev dependencies.
