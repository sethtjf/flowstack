# @sethtjf/oxlint-plugin-ui

Oxlint rules that enforce a design system in JS, JSX, TS, and TSX: token colors, spacing and radius scales, z-index layers, no arbitrary values, and design-system components instead of raw elements. Rule docs are in the [`ui` plugin README](../README.md#rules). Every scale is an option, so one package serves any repo; `/ui:capture` derives the options from a repo's own usage.

## Use

```jsonc
// .oxlintrc.json
{
  "jsPlugins": ["@sethtjf/oxlint-plugin-ui"],
  "plugins": ["react", "jsx-a11y"],
  "rules": {
    "ui/no-raw-color": "error",
    "ui/no-arbitrary-value": ["error", { "allow": ["grid-cols-[auto_1fr]"] }],
    "ui/spacing-scale": ["error", { "steps": [0, 1, 2, 3, 4, 6, 8, 12] }],
    "ui/radius-scale": ["error", { "allow": ["none", "md", "xl", "full"] }],
    "ui/z-index-scale": ["error", { "allow": [0, 10, 50] }],
    "ui/prefer-component": ["error", {
      "components": { "button": { "use": "Button", "from": "@/components/ui/button" } },
      "ignore": ["components/ui/"]
    }]
  }
}
```

Until the package is on npm, point `jsPlugins` at `index.js` in a flowstack checkout by absolute or config-relative path.

## Limits

- Oxlint JS plugins are alpha as of oxlint 1.98. Pin the oxlint version in each repo.
- Oxlint does not read plain CSS, Vue, Svelte, or Angular templates, so raw colors in `.css` files and those templates are not checked.
- Class strings are read from literals and template chunks. Classes assembled from variables at runtime are not checked.

## Develop

```bash
npm ci
npm test
```

Tests use oxlint's `RuleTester` with `node:test`. `scripts/validate.sh` at the repo root runs them.
