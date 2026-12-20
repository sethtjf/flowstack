#!/usr/bin/env python3
"""Propose oxlint-plugin-ui rule options from how a repo already uses Tailwind.

Scans JS, JSX, TS, and TSX files for class strings, counts spacing steps,
radius sizes, z-index layers, palette colors, raw colors, arbitrary values,
and raw HTML elements that have a design-system component, and reads
Tailwind v4 `@theme` blocks in CSS. Values used at least --min-uses times
(or defined in the theme) become the allowed scale; the rest are listed as
outliers with file and line so a person can decide.

Usage:
  capture.py [ROOT] [--min-uses N] [--plugin-spec SPEC] [--json] [--write]

--write merges the proposed rules into ROOT/.oxlintrc.json, keeping every
other key. Without it nothing is written. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

CODE_EXT = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", "out", "coverage", ".turbo", "vendor"}

SPACING = re.compile(
    r"^-?(p|px|py|pt|pr|pb|pl|ps|pe|m|mx|my|mt|mr|mb|ml|ms|me|gap|gap-x|gap-y|space-x|space-y)-([0-9]+(?:\.[0-9]+)?)$"
)
Z = re.compile(r"^-?z-(\[)?(-?[0-9]+)\]?$")
SIDES = {"t", "r", "b", "l", "s", "e", "tl", "tr", "br", "bl", "ss", "se", "es", "ee"}
PALETTE = (
    "slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|"
    "blue|indigo|violet|purple|fuchsia|pink|rose|taupe|mauve|mist|olive"
)
COLOR_UTIL = (
    r"(?:bg|text|border(?:-[xytrblse])?|ring|ring-offset|outline|fill|stroke|from|via|to|decoration|"
    r"divide|placeholder|caret|accent|shadow|inset-shadow|inset-ring|drop-shadow)"
)
PALETTE_CLASS = re.compile(rf"^{COLOR_UTIL}-(?:{PALETTE})-(?:50|[1-9]00|950)(?:/\S+)?$")
RAW_COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(")
ARBITRARY = re.compile(r"^(?:[a-z][a-z0-9-]*-\[[^\]\s]+\]|\[[a-z-]+:[^\]\s]+\])$")
STRING = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'|`(?:[^`\\]|\\.)*`')
THEME_BLOCK = re.compile(r"@theme\b[^{]*\{(.*?)\}", re.S)
THEME_VAR = re.compile(r"--([a-z0-9-]+)\s*:")

# shadcn/ui file name -> the raw element it replaces.
KNOWN_COMPONENTS = {
    "button": ("button", "Button"),
    "input": ("input", "Input"),
    "textarea": ("textarea", "Textarea"),
    "label": ("label", "Label"),
    "select": ("select", "Select"),
    "table": ("table", "Table"),
}


def utilities(value: str) -> list[str]:
    """Tailwind utilities in a class string, variants and `!` removed."""
    out = []
    for raw in value.split():
        depth = 0
        start = 0
        for i, c in enumerate(raw):
            if c in "[(":
                depth += 1
            elif c in "])":
                depth -= 1
            elif c == ":" and depth == 0:
                start = i + 1
        util = raw[start:].strip("!")
        if util:
            out.append(util)
    return out


def radius_size(util: str) -> str | None:
    if util == "rounded":
        return "DEFAULT"
    if not util.startswith("rounded-"):
        return None
    rest = util[len("rounded-"):]
    if "[" in rest or "(" in rest:
        return None
    if rest in SIDES:
        return "DEFAULT"
    head, _, tail = rest.partition("-")
    if tail and head in SIDES:
        return tail
    return rest


def list_files(root: Path) -> list[Path]:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard"],
            capture_output=True, text=True, check=True,
        ).stdout.splitlines()
        files = [root / p for p in out]
    except (OSError, subprocess.CalledProcessError):
        files = [p for p in root.rglob("*") if p.is_file()]
    return sorted(
        p for p in files
        if p.is_file() and not (set(p.relative_to(root).parts) & SKIP_DIRS)
    )


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def scan(root: Path) -> dict:
    spacing, radius, z = Counter(), Counter(), Counter()
    where = defaultdict(list)  # (kind, value) -> ["path:line", ...]
    palette, raw_colors, arbitrary, elements = Counter(), Counter(), Counter(), Counter()
    theme = {"radius": set(), "spacing": False, "colors": 0, "files": []}
    components = {}

    def note(kind, value, rel, line):
        if len(where[(kind, value)]) < 3:
            where[(kind, value)].append(f"{rel}:{line}")

    for path in list_files(root):
        rel = path.relative_to(root).as_posix()
        if path.suffix == ".css":
            text = path.read_text(encoding="utf-8", errors="replace")
            for block in THEME_BLOCK.findall(text):
                theme["files"].append(rel)
                for var in THEME_VAR.findall(block):
                    if var.startswith("radius-"):
                        theme["radius"].add(var[len("radius-"):])
                    elif var == "spacing":
                        theme["spacing"] = True
                    elif var.startswith("color-"):
                        theme["colors"] += 1
            continue
        if path.suffix not in CODE_EXT:
            continue
        stem = path.stem.lower()
        if "/components/ui/" in f"/{rel}" and stem in KNOWN_COMPONENTS and path.suffix in {".tsx", ".jsx"}:
            element, name = KNOWN_COMPONENTS[stem]
            from_path = "@/" + re.sub(r"^(src/)?", "", rel).rsplit(".", 1)[0]
            components[element] = {"use": name, "from": from_path}
        text = path.read_text(encoding="utf-8", errors="replace")
        in_library = "/components/ui/" in f"/{rel}"
        for m in re.finditer(r"<(button|input|textarea|select|label|table)\b", text):
            if in_library:
                continue
            elements[m.group(1)] += 1
            note("element", m.group(1), rel, line_of(text, m.start()))
        for m in STRING.finditer(text):
            body = m.group(0)[1:-1]
            if not body or "\n" in body and m.group(0)[0] != "`":
                continue
            line = line_of(text, m.start())
            for util in utilities(re.sub(r"\$\{[^}]*\}", " ", body)):
                s = SPACING.match(util)
                if s:
                    spacing[s.group(2)] += 1
                    note("spacing", s.group(2), rel, line)
                    continue
                size = radius_size(util)
                if size:
                    radius[size] += 1
                    note("radius", size, rel, line)
                    continue
                zm = Z.match(util)
                if zm:
                    value = ("-" if util.startswith("-") else "") + zm.group(2)
                    z[value] += 1
                    note("z", value, rel, line)
                if PALETTE_CLASS.match(util):
                    palette[util] += 1
                    note("palette", util, rel, line)
                if ARBITRARY.match(util):
                    arbitrary[util] += 1
                    note("arbitrary", util, rel, line)
                    if RAW_COLOR.search(util):
                        raw_colors[util] += 1
    return {
        "spacing": spacing, "radius": radius, "z": z, "palette": palette,
        "raw_colors": raw_colors, "arbitrary": arbitrary, "elements": elements,
        "components": components, "theme": theme, "where": where,
    }


def num_key(v: str) -> float:
    try:
        return float(v)
    except ValueError:
        return float("inf")


def propose(found: dict, min_uses: int, plugin_spec: str) -> dict:
    def keep(counter, extra=()):
        allowed = {v for v, n in counter.items() if n >= min_uses} | set(extra)
        outliers = {v: n for v, n in counter.items() if v not in allowed}
        return sorted(allowed, key=lambda v: (num_key(v), v)), outliers

    steps, spacing_out = keep(found["spacing"], {"0"})
    radius_allow, radius_out = keep(found["radius"], found["theme"]["radius"] | {"none", "full"})
    z_allow, z_out = keep(found["z"], {"0"})

    rules = {
        "ui/no-raw-color": "error",
        "ui/no-arbitrary-value": "error",
        "ui/spacing-scale": ["error", {"steps": [num_or_str(v) for v in steps]}],
        "ui/radius-scale": ["error", {"allow": radius_allow}],
        "ui/z-index-scale": ["error", {"allow": [num_or_str(v) for v in z_allow]}],
    }
    if found["components"]:
        rules["ui/prefer-component"] = [
            "error",
            {"components": dict(sorted(found["components"].items())), "ignore": ["components/ui/"]},
        ]
    config = {"jsPlugins": [plugin_spec], "plugins": ["react", "jsx-a11y"], "rules": rules}
    outliers = {
        "spacing": spacing_out, "radius": radius_out, "z": z_out,
        "palette": dict(found["palette"]), "arbitrary": dict(found["arbitrary"]),
        "raw_elements": {e: n for e, n in found["elements"].items() if e in found["components"]},
    }
    return {"config": config, "outliers": outliers}


def num_or_str(v: str):
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except ValueError:
        return v


def merge_config(path: Path, proposed: dict) -> dict:
    current = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    js = current.get("jsPlugins", [])
    for spec in proposed["jsPlugins"]:
        if spec not in js:
            js.append(spec)
    plugins = current.get("plugins", [])
    for p in proposed["plugins"]:
        if p not in plugins:
            plugins.append(p)
    rules = current.get("rules", {})
    rules.update(proposed["rules"])
    current.update({"jsPlugins": js, "plugins": plugins, "rules": rules})
    return current


def report(found: dict, result: dict, min_uses: int) -> str:
    where = found["where"]
    lines = ["# ui capture", ""]
    theme = found["theme"]
    if theme["files"]:
        lines.append(
            f"Theme: {', '.join(sorted(set(theme['files'])))} defines {theme['colors']} colors"
            f" and radius sizes {sorted(theme['radius']) or 'none'}."
        )
    else:
        lines.append("Theme: no Tailwind v4 `@theme` block found; scales come from usage only.")
    lines.append(f"Allowed values are those used at least {min_uses} times, plus theme values.")
    lines.append("")
    lines.append("## Proposed .oxlintrc.json")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(result["config"], indent=2))
    lines.append("```")
    lines.append("")
    lines.append("## Outliers (would fail the proposed rules)")
    kinds = {"spacing": "spacing", "radius": "radius", "z": "z", "palette": "palette",
             "arbitrary": "arbitrary", "raw_elements": "element"}
    any_out = False
    for key, kind in kinds.items():
        items = result["outliers"][key]
        if not items:
            continue
        any_out = True
        lines.append("")
        lines.append(f"### {key}")
        for value, n in sorted(items.items(), key=lambda kv: (-kv[1], kv[0])):
            locs = ", ".join(where.get((kind, value), []))
            lines.append(f"- `{value}` x{n}: {locs}")
    if not any_out:
        lines.append("")
        lines.append("None.")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--min-uses", type=int, default=3)
    ap.add_argument("--plugin-spec", default="@sethtjf/oxlint-plugin-ui")
    ap.add_argument("--json", action="store_true", help="print config and outliers as JSON")
    ap.add_argument("--write", action="store_true", help="merge the proposed rules into ROOT/.oxlintrc.json")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    found = scan(root)
    result = propose(found, args.min_uses, args.plugin_spec)
    if args.write:
        target = root / ".oxlintrc.json"
        merged = merge_config(target, result["config"])
        target.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {target}", file=sys.stderr)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        sys.stdout.write(report(found, result, args.min_uses))
    return 0


if __name__ == "__main__":
    sys.exit(main())
