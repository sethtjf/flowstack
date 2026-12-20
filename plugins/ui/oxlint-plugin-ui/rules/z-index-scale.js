import { classStringVisitors, utilities } from "../lib/classes.js";

const Z = /^-?z-(\[)?(-?[0-9]+|auto)\]?$/;

/** @type {import("eslint").Rule.RuleModule} */
export default {
  meta: {
    type: "problem",
    docs: { description: "z-index values, in classes or style objects, must come from the allowed layers." },
    schema: [
      {
        type: "object",
        properties: {
          allow: { type: "array", items: { type: ["string", "number"] } },
          attributes: { type: "array", items: { type: "string" } },
          callees: { type: "array", items: { type: "string" } },
        },
        required: ["allow"],
        additionalProperties: false,
      },
    ],
  },
  create(context) {
    const opts = context.options[0] || {};
    if (!opts.allow) return {};
    const allow = new Set(opts.allow.map(String));
    allow.add("auto");
    const list = opts.allow.join(", ");
    const visitors = classStringVisitors(opts, ({ node, value }) => {
      for (const { util } of utilities(value)) {
        const m = Z.exec(util);
        if (m && !allow.has(util.startsWith("-") ? `-${m[2]}` : m[2])) {
          context.report({ node, message: `\`${util}\` is not an allowed z-index layer. Allowed: ${list}.` });
        }
      }
    });
    return {
      ...visitors,
      Property(node) {
        const key = node.key && (node.key.name || node.key.value);
        if (key !== "zIndex") return;
        const v = node.value;
        const num = v && v.type === "Literal" ? v.value : v && v.type === "UnaryExpression" && v.argument.type === "Literal" ? -v.argument.value : null;
        if (num !== null && !allow.has(String(num))) {
          context.report({ node: v, message: `zIndex ${num} is not an allowed z-index layer. Allowed: ${list}.` });
        }
      },
    };
  },
};
