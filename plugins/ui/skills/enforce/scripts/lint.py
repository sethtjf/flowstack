#!/usr/bin/env python3
"""Run the repo's oxlint (with oxlint-plugin-ui rules) on UI files.

Modes:
  lint.py PATH...            lint these files or directories
  lint.py --changed [BASE]   lint JS/TS files changed since BASE (default HEAD), plus untracked
  lint.py --hook             Claude Code PostToolUse hook: read the hook JSON on stdin and lint
                             the edited file; on violations print them to stderr and exit 2 so
                             the agent sees them and fixes them

Uses the oxlint in the nearest node_modules/.bin above the config, else `oxlint` on PATH. The
config is the nearest .oxlintrc.json above the file. The hook does nothing (exit 0) when the file
is not JS or TS, when no config enables a `ui/` rule, or when oxlint is not installed, so it never
blocks a repo that has not opted in.

Exit codes: 0 clean or skipped, 1 violations (PATH and --changed modes), 2 violations (--hook),
3 oxlint or config not found (PATH and --changed modes). Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

CODE_EXT = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}
CONFIG = ".oxlintrc.json"


def find_up(start: Path, name: str) -> Path | None:
    cur = start if start.is_dir() else start.parent
    for d in [cur, *cur.parents]:
        if (d / name).exists():
            return d / name
    return None


def ui_config(start: Path) -> Path | None:
    """Nearest .oxlintrc.json that enables at least one ui/ rule."""
    cfg = find_up(start, CONFIG)
    if not cfg:
        return None
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    rules = data.get("rules", {})
    return cfg if any(k.startswith("ui/") and v != "off" for k, v in rules.items()) else None


def find_oxlint(cfg_dir: Path) -> str | None:
    for d in [cfg_dir, *cfg_dir.parents]:
        for name in ("oxlint", "oxlint.cmd"):
            candidate = d / "node_modules" / ".bin" / name
            if candidate.exists():
                return str(candidate)
    return shutil.which("oxlint")


def run_oxlint(binary: str, cfg: Path, targets: list[Path]) -> subprocess.CompletedProcess:
    cwd = cfg.parent
    args = [binary, "-c", str(cfg), "--format", "unix"]
    args += [os.path.relpath(t, cwd) for t in targets]
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def changed_files(base: str) -> list[Path]:
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if root.returncode != 0:
        return []
    top = Path(root.stdout.strip())
    names = set()
    for cmd in (
        ["git", "diff", "--name-only", "--diff-filter=ACMR", base],
        ["git", "ls-files", "--others", "--exclude-standard"],
    ):
        out = subprocess.run(cmd, cwd=top, capture_output=True, text=True)
        names.update(out.stdout.splitlines())
    return sorted(top / n for n in names if Path(n).suffix in CODE_EXT and (top / n).is_file())


def hook(stdin_text: str) -> int:
    try:
        payload = json.loads(stdin_text or "{}")
    except json.JSONDecodeError:
        return 0
    tool_input = payload.get("tool_input") or {}
    file_path = tool_input.get("file_path") or tool_input.get("path")
    if not file_path:
        return 0
    path = Path(file_path)
    if not path.is_absolute():
        path = Path(payload.get("cwd") or os.getcwd()) / path
    if path.suffix not in CODE_EXT or not path.is_file():
        return 0
    cfg = ui_config(path)
    if not cfg:
        return 0
    binary = find_oxlint(cfg.parent)
    if not binary:
        return 0
    proc = run_oxlint(binary, cfg, [path])
    if proc.returncode == 0:
        return 0
    out = (proc.stdout + proc.stderr).strip()
    sys.stderr.write(
        f"Design rules (oxlint-plugin-ui) failed for {file_path}. Fix these before moving on; "
        "if a rule is wrong for this repo, change its options in .oxlintrc.json instead of "
        f"working around it.\n{out}\n"
    )
    return 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--changed", nargs="?", const="HEAD", metavar="BASE")
    ap.add_argument("--hook", action="store_true")
    args = ap.parse_args(argv)

    if args.hook:
        return hook(sys.stdin.read())

    targets = changed_files(args.changed) if args.changed else [Path(p).resolve() for p in args.paths or ["."]]
    if not targets:
        print("no JS or TS files to lint")
        return 0
    cfg = ui_config(targets[0])
    if not cfg:
        print(f"error: no {CONFIG} with ui/ rules above {targets[0]}; run the capture skill first", file=sys.stderr)
        return 3
    binary = find_oxlint(cfg.parent)
    if not binary:
        print("error: oxlint not found; install it in the repo (npm i -D oxlint) or on PATH", file=sys.stderr)
        return 3
    proc = run_oxlint(binary, cfg, targets)
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    return 0 if proc.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
