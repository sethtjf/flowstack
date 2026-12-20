import { describe, it } from "node:test";
import { RuleTester } from "oxlint/plugins-dev";
import plugin from "../index.js";

RuleTester.describe = describe;
RuleTester.it = it;
const tester = new RuleTester({ languageOptions: { parserOptions: { lang: "tsx" } } });
const rule = (name) => plugin.rules[name];

tester.run("no-raw-color", rule("no-raw-color"), {
  valid: [
    `<div className="bg-primary text-muted-foreground" />`,
    `<div className={cn("bg-card", active && "ring-ring")} />`,
    `<div style={{ color: "var(--primary)" }} />`,
    { code: `<div className="bg-blue-500" />`, options: [{ allowPalette: true }] },
    { code: `<div className="bg-[#fff]" />`, options: [{ allow: ["bg-[#fff]"] }] },
    `const label = "#1 pick";`,
  ],
  invalid: [
    { code: `<div className="p-4 bg-[#0f172a]" />`, errors: [{ message: /Raw color in `bg-\[#0f172a\]`/ }] },
    { code: `<div className="hover:text-red-600/50" />`, errors: [{ message: /default Tailwind palette/ }] },
    { code: `<div className={cn("p-2", { "border-slate-200": open })} />`, errors: 1 },
    { code: `const b = cva("bg-white text-[rgb(0,0,0)]", { variants: { tone: { warn: "bg-amber-100" } } });`, errors: 2 },
    { code: `<div style={{ background: "#fafafa" }} />`, errors: [{ message: /Raw color `#fafafa` in style/ }] },
    { code: "<p className={`mt-2 ${x} fill-[oklch(0.7_0.1_200)]`} />", errors: 1 },
  ],
});

tester.run("no-arbitrary-value", rule("no-arbitrary-value"), {
  valid: [
    `<div className="p-4 grid-cols-3" />`,
    `<div className="[&>svg]:size-4" />`,
    { code: `<div className="grid-cols-[auto_1fr]" />`, options: [{ allow: ["grid-cols-[auto_1fr]"] }] },
    { code: `<div className="w-[var(--sidebar)]" />`, options: [{ allowPatterns: ["^\\w+-\\[var\\("] }] },
  ],
  invalid: [
    { code: `<div className="p-[13px]" />`, errors: [{ message: /Arbitrary value `p-\[13px\]`/ }] },
    { code: `<div className="md:[mask-type:alpha]" />`, errors: 1 },
    { code: `<div className="bg-(--brand)" />`, errors: 1 },
    { code: `clsx("top-[3px]", "left-[7px]")`, errors: 2 },
  ],
});

const spacing = [{ steps: [0, 1, 2, 4, 6, 8] }];
tester.run("spacing-scale", rule("spacing-scale"), {
  valid: [
    { code: `<div className="p-4 gap-2 -mt-1 space-x-reverse px-px mx-auto" />`, options: spacing },
    { code: `<div className="p-[13px]" />`, options: spacing },
    `<div className="p-3" />`,
  ],
  invalid: [
    { code: `<div className="p-3" />`, options: spacing, errors: [{ message: /`p-3` is off the spacing scale. Allowed steps: 0, 1, 2, 4, 6, 8\./ }] },
    { code: `<div className="sm:-mx-5 gap-x-2.5" />`, options: spacing, errors: 2 },
  ],
});

const radius = [{ allow: ["none", "md", "full"] }];
tester.run("radius-scale", rule("radius-scale"), {
  valid: [
    { code: `<div className="rounded-md rounded-t-none rounded-full" />`, options: radius },
    { code: `<div className="rounded-[3px]" />`, options: radius },
  ],
  invalid: [
    { code: `<div className="rounded" />`, options: radius, errors: [{ message: /`rounded` is off the radius scale/ }] },
    { code: `<div className="rounded-tl-xl rounded-b" />`, options: radius, errors: 2 },
  ],
});

const layers = [{ allow: [0, 10, 50] }];
tester.run("z-index-scale", rule("z-index-scale"), {
  valid: [
    { code: `<div className="z-10 z-auto" style={{ zIndex: 50 }} />`, options: layers },
  ],
  invalid: [
    { code: `<div className="z-[999]" />`, options: layers, errors: [{ message: /`z-\[999\]` is not an allowed z-index layer/ }] },
    { code: `<div className="z-40" style={{ zIndex: 9999 }} />`, options: layers, errors: 2 },
  ],
});

const components = [{ components: { button: { use: "Button", from: "@/components/ui/button" }, input: { use: "Input" } }, ignore: ["components/ui/"] }];
tester.run("prefer-component", rule("prefer-component"), {
  valid: [
    { code: `<Button>Save</Button>`, options: components },
    { code: `<button>Save</button>`, options: components, filename: "src/components/ui/button.tsx" },
    { code: `<a href="/">Home</a>`, options: components },
  ],
  invalid: [
    { code: `<button onClick={save}>Save</button>`, options: components, errors: [{ message: "Use `<Button>` from `@/components/ui/button` instead of a raw `<button>`." }] },
    { code: `<form><input name="q" /></form>`, options: components, errors: [{ message: "Use `<Input>` instead of a raw `<input>`." }] },
  ],
});
