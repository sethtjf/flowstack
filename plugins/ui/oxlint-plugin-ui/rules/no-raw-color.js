import { classStringVisitors, collectStrings, matchesAny, utilities } from "../lib/classes.js";

const PALETTE = [
  "slate", "gray", "zinc", "neutral", "stone", "red", "orange", "amber", "yellow", "lime",
  "green", "emerald", "teal", "cyan", "sky", "blue", "indigo", "violet", "purple", "fuchsia",
  "pink", "rose", "taupe", "mauve", "mist", "olive",
];
const COLOR_UTIL =
  "(?:bg|text|border(?:-[xytrblse])?|ring|ring-offset|outline|fill|stroke|from|via|to|decoration|divide|placeholder|caret|accent|shadow|inset-shadow|inset-ring|drop-shadow)";
const PALETTE_CLASS = new RegExp(`^${COLOR_UTIL}-(?:${PALETTE.join("|")})-(?:50|[1-9]00|950)(?:/\\S+)?$`);
const RAW_COLOR = /#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(/;

/** @type {import("eslint").Rule.RuleModule} */
export default {
  meta: {
    type: "problem",
    docs: { description: "Colors must come from design tokens: no hex, rgb(), hsl(), oklch(), or Tailwind default palette classes." },
    schema: [
      {
        type: "object",
        properties: {
          allow: { type: "array", items: { type: "string" } },
          allowPatterns: { type: "array", items: { type: "string" } },
          allowPalette: { type: "boolean" },
          attributes: { type: "array", items: { type: "string" } },
          callees: { type: "array", items: { type: "string" } },
        },
        additionalProperties: false,
      },
    ],
  },
  create(context) {
    const opts = context.options[0] || {};
    const allowed = (v) => matchesAny(v, opts.allow, opts.allowPatterns);
    const visitors = classStringVisitors(opts, ({ node, value }) => {
      for (const { util } of utilities(value)) {
        if (allowed(util)) continue;
        if (RAW_COLOR.test(util)) {
          context.report({ node, message: `Raw color in \`${util}\`. Use a color token instead.` });
        } else if (!opts.allowPalette && PALETTE_CLASS.test(util)) {
          context.report({ node, message: `\`${util}\` uses the default Tailwind palette. Use a theme color token instead.` });
        }
      }
    });
    return {
      ...visitors,
      JSXAttribute(node) {
        visitors.JSXAttribute(node);
        if (node.name && node.name.name === "style" && node.value) {
          for (const { node: s, value } of collectStrings(node.value)) {
            if (RAW_COLOR.test(value) && !allowed(value)) {
              context.report({ node: s, message: `Raw color \`${value}\` in style. Use a CSS variable from the theme instead.` });
            }
          }
        }
      },
    };
  },
};
