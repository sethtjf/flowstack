import { classStringVisitors, utilities } from "../lib/classes.js";

const SPACING = /^-?(p|px|py|pt|pr|pb|pl|ps|pe|m|mx|my|mt|mr|mb|ml|ms|me|gap|gap-x|gap-y|space-x|space-y)-([0-9]+(?:\.[0-9]+)?)$/;

/** @type {import("eslint").Rule.RuleModule} */
export default {
  meta: {
    type: "problem",
    docs: { description: "Padding, margin, gap, and space utilities must use an allowed step of the spacing scale." },
    schema: [
      {
        type: "object",
        properties: {
          steps: { type: "array", items: { type: ["string", "number"] } },
          attributes: { type: "array", items: { type: "string" } },
          callees: { type: "array", items: { type: "string" } },
        },
        required: ["steps"],
        additionalProperties: false,
      },
    ],
  },
  create(context) {
    const opts = context.options[0] || {};
    if (!opts.steps) return {};
    const steps = new Set(opts.steps.map(String));
    const list = [...steps].join(", ");
    return classStringVisitors(opts, ({ node, value }) => {
      for (const { util } of utilities(value)) {
        const m = SPACING.exec(util);
        if (m && !steps.has(m[2])) {
          context.report({ node, message: `\`${util}\` is off the spacing scale. Allowed steps: ${list}.` });
        }
      }
    });
  },
};
