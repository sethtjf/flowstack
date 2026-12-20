import { classStringVisitors, matchesAny, utilities } from "../lib/classes.js";

/** @type {import("eslint").Rule.RuleModule} */
export default {
  meta: {
    type: "problem",
    docs: { description: "No Tailwind arbitrary values or properties such as p-[13px] or [mask-type:alpha]; add the value to the theme instead." },
    schema: [
      {
        type: "object",
        properties: {
          allow: { type: "array", items: { type: "string" } },
          allowPatterns: { type: "array", items: { type: "string" } },
          attributes: { type: "array", items: { type: "string" } },
          callees: { type: "array", items: { type: "string" } },
        },
        additionalProperties: false,
      },
    ],
  },
  create(context) {
    const opts = context.options[0] || {};
    return classStringVisitors(opts, ({ node, value }) => {
      for (const { util } of utilities(value)) {
        if (!util.includes("[") && !/-\(--/.test(util)) continue;
        if (matchesAny(util, opts.allow, opts.allowPatterns)) continue;
        context.report({ node, message: `Arbitrary value \`${util}\` is off the design scale. Add it to the theme or use an existing token.` });
      }
    });
  },
};
