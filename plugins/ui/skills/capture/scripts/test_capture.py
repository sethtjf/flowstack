"""Tests for capture.py. Standard library only: python3 -B -I test_capture.py"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import capture  # noqa: E402

CARD = """import { cn } from "@/lib/utils";
export function Card({ open }) {
  return (
    <div className={cn("p-4 rounded-md md:p-2", open && "z-50 text-blue-600 bg-[#fff]")}>
      <button className="px-4 py-2 rounded-md">Go</button>
      <span className="p-3 rounded-lg z-[999]">{`p-4 ${x} gap-2`}</span>
    </div>
  );
}
"""
MORE = """export const List = () => <ul className="p-4 gap-2 p-2 rounded-md gap-2 z-50 z-50" title="[object Object]" />;"""
BUTTON = """export const Button = (p) => <button className="px-4 rounded-md" {...p} />;"""
THEME = """@import "tailwindcss";
@theme {
  --spacing: 0.25rem;
  --radius-card: 14px;
  --color-brand: oklch(0.6 0.2 250);
}
"""


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "src/components/ui").mkdir(parents=True)
        (self.root / "src/Card.tsx").write_text(CARD)
        (self.root / "src/List.tsx").write_text(MORE)
        (self.root / "src/components/ui/button.tsx").write_text(BUTTON)
        (self.root / "src/app.css").write_text(THEME)
        (self.root / "node_modules/x").mkdir(parents=True)
        (self.root / "node_modules/x/index.js").write_text('const a = "p-7 p-7 p-7";')

    def tearDown(self):
        self.tmp.cleanup()

    def run_capture(self, min_uses=3):
        found = capture.scan(self.root)
        return found, capture.propose(found, min_uses, "@sethtjf/oxlint-plugin-ui")

    def test_utilities_strip_variants_and_important(self):
        self.assertEqual(
            capture.utilities("md:hover:!p-4 -mt-2 [&>svg]:size-4 bg-[url(a:b)] p-1!"),
            ["p-4", "-mt-2", "size-4", "bg-[url(a:b)]", "p-1"],
        )

    def test_radius_size(self):
        self.assertEqual(capture.radius_size("rounded"), "DEFAULT")
        self.assertEqual(capture.radius_size("rounded-t"), "DEFAULT")
        self.assertEqual(capture.radius_size("rounded-tl-xl"), "xl")
        self.assertEqual(capture.radius_size("rounded-2xl"), "2xl")
        self.assertIsNone(capture.radius_size("rounded-[3px]"))
        self.assertIsNone(capture.radius_size("p-4"))

    def test_scales_come_from_usage_and_theme(self):
        found, result = self.run_capture()
        rules = result["config"]["rules"]
        self.assertEqual(rules["ui/spacing-scale"][1]["steps"], [0, 2, 4])
        self.assertEqual(rules["ui/radius-scale"][1]["allow"], ["card", "full", "md", "none"])
        self.assertEqual(rules["ui/z-index-scale"][1]["allow"], [0, 50])
        self.assertEqual(found["theme"]["colors"], 1)
        self.assertTrue(found["theme"]["spacing"])

    def test_skips_node_modules(self):
        found, _ = self.run_capture()
        self.assertNotIn("7", found["spacing"])

    def test_outliers_name_the_files(self):
        found, result = self.run_capture()
        out = result["outliers"]
        self.assertEqual(out["spacing"], {"3": 1})
        self.assertEqual(out["radius"], {"lg": 1})
        self.assertEqual(out["z"], {"999": 1})
        self.assertEqual(out["palette"], {"text-blue-600": 1})
        self.assertEqual(set(out["arbitrary"]), {"bg-[#fff]", "z-[999]"})
        self.assertEqual(out["raw_elements"], {"button": 1})
        self.assertIn("src/Card.tsx:6", found["where"][("radius", "lg")])

    def test_component_library_detected(self):
        _, result = self.run_capture()
        pc = result["config"]["rules"]["ui/prefer-component"][1]
        self.assertEqual(pc["components"], {"button": {"use": "Button", "from": "@/components/ui/button"}})
        self.assertEqual(pc["ignore"], ["components/ui/"])

    def test_non_class_brackets_are_not_arbitrary(self):
        found, _ = self.run_capture()
        self.assertFalse(any(k.startswith("[object") for k in found["arbitrary"]))

    def test_write_merges_and_keeps_other_keys(self):
        cfg = self.root / ".oxlintrc.json"
        cfg.write_text(json.dumps({"rules": {"no-console": "warn"}, "jsPlugins": ["./local.js"], "env": {"browser": True}}))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = capture.main([str(self.root), "--write", "--json"])
        self.assertEqual(rc, 0)
        merged = json.loads(cfg.read_text())
        self.assertEqual(merged["env"], {"browser": True})
        self.assertEqual(merged["rules"]["no-console"], "warn")
        self.assertIn("ui/spacing-scale", merged["rules"])
        self.assertEqual(merged["jsPlugins"], ["./local.js", "@sethtjf/oxlint-plugin-ui"])

    def test_report_lists_outliers(self):
        found, result = self.run_capture()
        text = capture.report(found, result, 3)
        self.assertIn("`lg` x1: src/Card.tsx:6", text)
        self.assertIn('"ui/no-raw-color": "error"', text)

    def test_missing_root_is_an_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(capture.main([str(self.root / "nope")]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
