---
name: enforce
description: Check UI code against the repo's design rules and fix it. Runs oxlint with oxlint-plugin-ui on a diff or path, fixes every violation, then reviews only what no lint rule can check, and turns any finding that keeps recurring into a proposed lint rule. Use when asked to enforce the design, check a UI diff, fix design violations, review a screen against the design system, or before opening a PR that touches UI.
argument-hint: "[path, or --changed BASE] (defaults to files changed since HEAD)"
compatibility: Needs python3 3.9+, and oxlint 1.98 or later with oxlint-plugin-ui configured in the repo (run /ui:capture first).
---

# Enforce

Lint first, judge second. The lint rules are the design; this skill makes code pass them and keeps the judgment layer small.

## Steps

1. **Lint.** Run the repo's oxlint through the wrapper:

   ```bash
   python3 -B "${CLAUDE_PLUGIN_ROOT}/skills/enforce/scripts/lint.py" --changed     # or: lint.py <path>...
   ```

   Exit 3 means there is no `.oxlintrc.json` with `ui/` rules or no oxlint: offer `/ui:capture` and stop.

2. **Fix every violation.** Map each one to the token, scale step, or component the message names. Re-run until it exits 0. Never silence a rule with an `oxlint-disable` comment or by moving a value into a variable to hide it from the rule. If a violation is a value the design should allow, ask the user through the ask-user tool whether to add it to the rule's options in `.oxlintrc.json`, recommending the fix in code.

3. **Review what lint can't check.** Only then, and only on the changed files: visual hierarchy, interaction states (hover, focus, disabled, loading), empty and error states, and `DESIGN.md` rules. Use `emil:emil-ui-review` and `design:accessibility-review` when installed; otherwise check those four items yourself. Report each finding with file and line.

4. **Shrink the judgment layer.** For any review finding that is a pattern over class strings or JSX (it would recur and a regex or AST match could catch it), draft a new rule for `oxlint-plugin-ui` with valid and invalid test cases and offer it as a flowstack PR, rather than adding it to `DESIGN.md`.

5. **Hand off.** Commit fixes on a branch. Report: violations fixed per rule, any options changed (with the user's approval), review findings, and proposed new rules. Push only with approval.

## The hook

The `ui` plugin also installs a `PostToolUse` hook that runs `lint.py --hook` on every JS or TS file Claude writes or edits. In a repo with `ui/` rules configured, violations come back to the agent at once and must be fixed before moving on. In any other repo the hook does nothing.
