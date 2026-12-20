/** @type {import("eslint").Rule.RuleModule} */
export default {
  meta: {
    type: "suggestion",
    docs: { description: "Use the design system's component instead of a raw HTML element, such as Button instead of <button>." },
    schema: [
      {
        type: "object",
        properties: {
          components: {
            type: "object",
            additionalProperties: {
              type: "object",
              properties: { use: { type: "string" }, from: { type: "string" } },
              required: ["use"],
              additionalProperties: false,
            },
          },
          ignore: { type: "array", items: { type: "string" } },
        },
        required: ["components"],
        additionalProperties: false,
      },
    ],
  },
  create(context) {
    const opts = context.options[0] || {};
    const components = opts.components || {};
    const file = (context.filename || "").replace(/\\/g, "/");
    if ((opts.ignore || []).some((part) => file.includes(part))) return {};
    return {
      JSXOpeningElement(node) {
        if (!node.name || node.name.type !== "JSXIdentifier") return;
        const target = components[node.name.name];
        if (!target) return;
        const from = target.from ? ` from \`${target.from}\`` : "";
        context.report({ node: node.name, message: `Use \`<${target.use}>\`${from} instead of a raw \`<${node.name.name}>\`.` });
      },
    };
  },
};
