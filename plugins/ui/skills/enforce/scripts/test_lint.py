"""Tests for lint.py with a fake oxlint. Standard library only: python3 -B -I test_lint.py"""

import contextlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "lint.py"

FAKE_OXLINT = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
Path(os.environ["FAKE_LOG"]).write_text(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}))
targets = [a for a in sys.argv[1:] if a.endswith((".tsx", ".ts", ".js", ".jsx"))]
bad = [t for t in targets if "Bad" in t]
for t in bad:
    print(f"{t}:1:1: `p-3` is off the spacing scale. [Error/ui(spacing-scale)]")
sys.exit(1 if bad else 0)
"""


def run(args, stdin="", env=None):
    return subprocess.run(
        [sys.executable, "-B", "-I", str(SCRIPT), *args],
        input=stdin, capture_output=True, text=True, env=env,
    )


class LintTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "src").mkdir()
        (self.root / "src/Bad.tsx").write_text("<div className='p-3' />")
        (self.root / "src/Good.tsx").write_text("<div className='p-4' />")
        (self.root / "src/notes.md").write_text("# hi")
        bin_dir = self.root / "node_modules/.bin"
        bin_dir.mkdir(parents=True)
        fake = bin_dir / "oxlint"
        fake.write_text(FAKE_OXLINT)
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        self.log = self.root / "fake.log"
        self.env = {**os.environ, "FAKE_LOG": str(self.log), "PATH": "/usr/bin:/bin"}
        self.write_config({"ui/spacing-scale": ["error", {"steps": [0, 4]}]})

    def tearDown(self):
        self.tmp.cleanup()

    def write_config(self, rules):
        (self.root / ".oxlintrc.json").write_text(json.dumps({"jsPlugins": ["x"], "rules": rules}))

    def hook(self, file_path, **extra):
        payload = {"tool_name": "Edit", "tool_input": {"file_path": str(file_path)}, **extra}
        return run(["--hook"], json.dumps(payload), self.env)

    def test_hook_blocks_on_violations(self):
        proc = self.hook(self.root / "src/Bad.tsx")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Design rules (oxlint-plugin-ui) failed", proc.stderr)
        self.assertIn("ui(spacing-scale)", proc.stderr)
        call = json.loads(self.log.read_text())
        self.assertEqual(Path(call["cwd"]).resolve(), self.root.resolve())
        self.assertIn("--format", call["argv"])
        self.assertIn(os.path.join("src", "Bad.tsx"), call["argv"])

    def test_hook_passes_clean_file(self):
        proc = self.hook(self.root / "src/Good.tsx")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")

    def test_hook_resolves_relative_path_against_cwd(self):
        proc = self.hook("src/Bad.tsx", cwd=str(self.root))
        self.assertEqual(proc.returncode, 2)

    def test_hook_skips_non_code_files(self):
        proc = self.hook(self.root / "src/notes.md")
        self.assertEqual(proc.returncode, 0)
        self.assertFalse(self.log.exists())

    def test_hook_skips_repo_without_ui_rules(self):
        self.write_config({"no-console": "warn", "ui/spacing-scale": "off"})
        proc = self.hook(self.root / "src/Bad.tsx")
        self.assertEqual(proc.returncode, 0)
        self.assertFalse(self.log.exists())

    def test_hook_skips_when_oxlint_missing(self):
        (self.root / "node_modules/.bin/oxlint").unlink()
        proc = self.hook(self.root / "src/Bad.tsx")
        self.assertEqual(proc.returncode, 0)

    def test_hook_ignores_bad_json(self):
        self.assertEqual(run(["--hook"], "not json", self.env).returncode, 0)

    def test_paths_mode_reports_and_fails(self):
        proc = run([str(self.root / "src/Bad.tsx"), str(self.root / "src/Good.tsx")], env=self.env)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("ui(spacing-scale)", proc.stdout)

    def test_paths_mode_without_config(self):
        (self.root / ".oxlintrc.json").unlink()
        proc = run([str(self.root / "src/Bad.tsx")], env=self.env)
        self.assertEqual(proc.returncode, 3)
        self.assertIn("run the capture skill first", proc.stderr)

    def test_changed_mode_lints_only_changed_code(self):
        git = lambda *a: subprocess.run(["git", "-C", str(self.root), *a], capture_output=True, check=True)
        git("init", "-q")
        git("-c", "user.email=t@t", "-c", "user.name=t", "add", "src/Good.tsx", ".oxlintrc.json")
        git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
        proc = subprocess.run(
            [sys.executable, "-B", "-I", str(SCRIPT), "--changed"],
            cwd=self.root, capture_output=True, text=True, env=self.env,
        )
        self.assertEqual(proc.returncode, 1, proc.stderr)
        argv = json.loads(self.log.read_text())["argv"]
        self.assertIn(os.path.join("src", "Bad.tsx"), argv)
        self.assertNotIn(os.path.join("src", "Good.tsx"), argv)
        self.assertFalse(any(a.endswith(".md") for a in argv))


if __name__ == "__main__":
    unittest.main(verbosity=1)
