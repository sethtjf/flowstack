// Finds class strings in JSX and class-builder calls, and splits them into
// Tailwind utilities. Shared by every rule in this package.

export const DEFAULT_ATTRIBUTES = ["className", "class"];
export const DEFAULT_CALLEES = ["cn", "clsx", "cx", "cva", "tv", "twMerge", "twJoin", "classNames"];

export function settings(options) {
  const opts = options || {};
  return {
    attributes: new Set(opts.attributes || DEFAULT_ATTRIBUTES),
    callees: new Set(opts.callees || DEFAULT_CALLEES),
  };
}

function calleeName(node) {
  if (!node) return null;
  if (node.type === "Identifier") return node.name;
  if (node.type === "MemberExpression" && !node.computed && node.property) return node.property.name;
  return null;
}

function isString(node) {
  return node && node.type === "Literal" && typeof node.value === "string";
}

// Every string literal and template chunk under `node`, as { node, value }.
export function collectStrings(node, out = []) {
  if (!node || typeof node !== "object") return out;
  if (isString(node)) {
    out.push({ node, value: node.value });
    return out;
  }
  if (node.type === "TemplateLiteral") {
    for (const q of node.quasis) out.push({ node: q, value: q.value.cooked ?? q.value.raw });
    for (const e of node.expressions) collectStrings(e, out);
    return out;
  }
  if (node.type === "TaggedTemplateExpression") return collectStrings(node.quasi, out);
  for (const key of Object.keys(node)) {
    if (key === "parent" || key === "loc" || key === "range" || key === "type") continue;
    const child = node[key];
    if (Array.isArray(child)) child.forEach((c) => collectStrings(c, out));
    else if (child && typeof child === "object" && typeof child.type === "string") collectStrings(child, out);
  }
  return out;
}

// Calls `onClassString({ node, value })` for each class string in a file.
// Strings inside a class-builder call that sits inside a className attribute
// are reported once.
export function classStringVisitors(options, onClassString) {
  const { attributes, callees } = settings(options);
  const seen = new WeakSet();
  const emit = (root) => {
    for (const s of collectStrings(root)) {
      if (seen.has(s.node)) continue;
      seen.add(s.node);
      onClassString(s);
    }
  };
  return {
    JSXAttribute(node) {
      const name = node.name && node.name.type === "JSXIdentifier" ? node.name.name : null;
      if (!name || !attributes.has(name) || !node.value) return;
      emit(node.value);
    },
    CallExpression(node) {
      if (callees.has(calleeName(node.callee))) emit({ type: "ArrayExpression", elements: node.arguments });
    },
  };
}

// Splits "md:hover:!p-4 -mt-2" into utilities with variants and the
// important marker removed. Brackets keep their contents together, so
// "[&>svg]:size-4" yields "size-4" and "bg-[url(a:b)]" stays whole.
export function utilities(value) {
  const out = [];
  for (const raw of value.split(/\s+/)) {
    if (!raw) continue;
    let depth = 0;
    let start = 0;
    for (let i = 0; i < raw.length; i++) {
      const c = raw[i];
      if (c === "[" || c === "(") depth++;
      else if (c === "]" || c === ")") depth--;
      else if (c === ":" && depth === 0) start = i + 1;
    }
    let util = raw.slice(start);
    if (util.startsWith("!")) util = util.slice(1);
    if (util.endsWith("!")) util = util.slice(0, -1);
    if (util) out.push({ raw, util });
  }
  return out;
}

export function matchesAny(value, exact, patterns) {
  if (exact && exact.includes(value)) return true;
  return (patterns || []).some((p) => new RegExp(p).test(value));
}
