import { classStringVisitors, utilities } from "../lib/classes.js";

const SIDES = new Set(["t", "r", "b", "l", "s", "e", "tl", "tr", "br", "bl", "ss", "se", "es", "ee"]);

// "rounded" -> "DEFAULT", "rounded-t" -> "DEFAULT", "rounded-t-lg" -> "lg", "rounded-xl" -> "xl".
export function radiusSize(util) {
  if (util === "rounded") return "DEFAULT";
  if (!util.startsWith("rounded-")) return null;
  const rest = util.slice("rounded-".length);
  if (rest.includes("[") || rest.includes("(")) return null;
  if (SIDES.has(rest)) return "DEFAULT";
  const dash = rest.indexOf("-");
  if (dash > 0 && SIDES.has(rest.slice(0, dash))) return rest.slice(dash + 1);
  return rest;
}

/** @type {import("eslint").Rule.RuleModule} */
export default {
  meta: {
    type: "problem",
    docs: { description: "Border radius utilities must use an allowed size. Bare `rounded` is the size `DEFAULT`." },
    schema: [
      {
        type: "object",
        properties: {
          allow: { type: "array", items: { type: "string" } },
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
    const allow = new Set(opts.allow);
    return classStringVisitors(opts, ({ node, value }) => {
      for (const { util } of utilities(value)) {
        const size = radiusSize(util);
        if (size && !allow.has(size)) {
          context.report({ node, message: `\`${util}\` is off the radius scale. Allowed sizes: ${opts.allow.join(", ")}.` });
        }
      }
    });
  },
};
