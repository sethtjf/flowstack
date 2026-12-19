#!/usr/bin/env python3
"""Tests for catalog_metrics.py, score.py, and rubric/doc consistency.

Uses only the Python standard library so it runs anywhere, including CI.

Usage: python3 -B -I scripts/test_audit.py
"""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
METRICS = HERE / "catalog_metrics.py"
SCORE = HERE / "score.py"
RUBRIC_PATH = SKILL_DIR / "assets" / "rubric.json"
RUBRIC_MD_PATH = SKILL_DIR / "references" / "RUBRIC.md"
SCHEMA_PATH = SKILL_DIR / "assets" / "audit.schema.json"
SKILL_MD_PATH = SKILL_DIR / "SKILL.md"


def load_rubric():
    return json.loads(RUBRIC_PATH.read_text(encoding="utf-8"))


def all_passing_checks(rubric):
    checks = []
    for cat in rubric["categories"]:
        for c in cat["checks"]:
            entry = {
                "id": c["id"],
                "result": "pass",
                "confidence": "verified",
                "note": "verified in fixture",
            }
            if c["per_tool"]:
                entry["score"] = 1.0
            checks.append(entry)
    return checks


def sample_change(check_ids, title="Fix check", line=10):
    return {
        "title": title,
        "check_ids": check_ids,
        "locations": [{"file": "src/server.py", "line": line}],
        "evidence": "observed in fixture",
        "change": "apply the concrete fix",
        "effort": "S",
        "breaking": False,
    }


def run_script(script, *args):
    return subprocess.run(
        [sys.executable, "-B", "-I", str(script), *args],
        capture_output=True,
        text=True,
    )


class CatalogMetricsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_analyzes_tools_list_and_near_duplicates(self):
        tools = {
            "tools": [
                {
                    "name": "contacts_list",
                    "title": "List contacts",
                    "description": "List customer contacts with cursor pagination.",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "filter": {
                                "type": "object",
                                "description": "Filter criteria",
                                "properties": {
                                    "tags": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "key": {"type": "string"}
                                            },
                                        },
                                    }
                                },
                            }
                        },
                    },
                    "outputSchema": {"type": "object"},
                    "annotations": {
                        "readOnlyHint": True,
                        "destructiveHint": False,
                        "idempotentHint": True,
                        "openWorldHint": False,
                    },
                },
                {
                    "name": "contacts_fetch",
                    "description": "List customer contacts with cursor pagination.",
                    "inputSchema": {"type": "string"},
                },
                {
                    "name": "contacts_fetch",
                    "description": "Duplicate name.",
                },
            ]
        }
        src = self.dir / "tools.json"
        out = self.dir / "metrics.json"
        src.write_text(json.dumps(tools), encoding="utf-8")

        p = run_script(METRICS, str(src), "--out", str(out))
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["tool_count"], 3)
        self.assertEqual(data["duplicate_names"], ["contacts_fetch"])
        self.assertTrue(any(d["a"] == "contacts_list" and d["b"] == "contacts_fetch" for d in data["near_duplicates"]))
        first = data["tools"][0]
        self.assertEqual(first["input_schema_depth"], 4)
        self.assertIn("filter.tags[].key", first["props_missing_description"])
        self.assertEqual(first["annotations_missing"], [])
        self.assertFalse(data["tools"][1]["input_schema_is_object"])

    def test_accepts_bare_list_jsonrpc_and_empty(self):
        for name, payload, expected in [
            ("bare.json", [{"name": "a_b", "description": "x"}], 1),
            ("rpc.json", {"jsonrpc": "2.0", "result": {"tools": [{"name": "a_b"}]}}, 1),
            ("empty.json", {"tools": []}, 0),
        ]:
            path = self.dir / name
            path.write_text(json.dumps(payload), encoding="utf-8")
            p = run_script(METRICS, str(path))
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(json.loads(p.stdout)["tool_count"], expected)

    def test_invalid_json_exits_cleanly(self):
        bad = self.dir / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        p = run_script(METRICS, str(bad))
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("Traceback", p.stderr)
        self.assertIn("error:", p.stderr)


class ScoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.rubric = load_rubric()

    def tearDown(self):
        self.tmp.cleanup()

    def write_inputs(self, checks, changes, protocol_version="2026-07-28"):
        (self.dir / "checks.json").write_text(
            json.dumps(
                {
                    "server": {
                        "name": "demo-mcp",
                        "path": "src",
                        "language": "Python",
                        "protocol_version": protocol_version,
                        "extraction": "static",
                    },
                    "checks": checks,
                }
            ),
            encoding="utf-8",
        )
        (self.dir / "changes.json").write_text(json.dumps(changes), encoding="utf-8")

    def test_all_passing_scores_100_and_matches_schema(self):
        self.write_inputs(all_passing_checks(self.rubric), [])
        p = run_script(SCORE, str(self.dir))
        self.assertEqual(p.returncode, 0, p.stderr)
        audit = json.loads((self.dir / "mcp-audit.json").read_text(encoding="utf-8"))
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        for key in schema["required"]:
            self.assertIn(key, audit)
        for key in schema["properties"]["score"]["required"]:
            self.assertIn(key, audit["score"])
        self.assertEqual(audit["score"]["overall"], 100)
        self.assertEqual(audit["score"]["grade"], "A")
        self.assertFalse(audit["score"]["capped"])
        self.assertTrue((self.dir / "scorecard.md").is_file())

    def test_version_gating_and_na_redistribution(self):
        checks = all_passing_checks(self.rubric)
        for c in checks:
            if c["id"].startswith("AUTH-"):
                c["result"] = "na"
                c.pop("confidence", None)
                c["note"] = "stdio-only server"
        self.write_inputs(checks, [], protocol_version="2025-06-18")
        p = run_script(SCORE, str(self.dir))
        self.assertEqual(p.returncode, 0, p.stderr)
        audit = json.loads((self.dir / "mcp-audit.json").read_text(encoding="utf-8"))
        self.assertEqual(audit["score"]["overall"], 100)
        self.assertEqual(set(audit["score"]["advisory"]), {"INP-6", "LST-1", "LST-4"})
        auth_cat = next(c for c in audit["score"]["categories"] if c["id"] == "AUTH")
        self.assertEqual(auth_cat["effective_weight"], 0.0)

    def test_cap_limits_score_to_69_and_sets_p0(self):
        checks = all_passing_checks(self.rubric)
        for c in checks:
            if c["id"] == "ANN-1":
                c["result"] = "pass"
                c["score"] = 0.95
                c["cap_triggered"] = True
                c["note"] = "one write tool sets readOnlyHint: true"
            elif c["id"] == "CAT-1":
                c["result"] = "fail"
            elif c["id"] == "SEC-3":
                c["result"] = "fail"
        changes = [
            sample_change(["SEC-3"], title="Delimit untrusted content", line=30),
            sample_change(["CAT-1"], title="Shape tools around intent", line=20),
            sample_change(["ANN-1"], title="Fix readOnlyHint", line=10),
        ]
        self.write_inputs(checks, changes)
        p = run_script(SCORE, str(self.dir))
        self.assertEqual(p.returncode, 0, p.stderr)
        audit = json.loads((self.dir / "mcp-audit.json").read_text(encoding="utf-8"))
        self.assertTrue(audit["score"]["capped"])
        self.assertEqual(audit["score"]["overall"], 69)
        self.assertEqual(audit["score"]["grade"], "D")
        self.assertEqual([c["priority"] for c in audit["changes"]], ["P0", "P1", "P2"])
        self.assertEqual([c["id"] for c in audit["changes"]], ["CHG-001", "CHG-002", "CHG-003"])
        self.assertEqual(audit["changes"][0]["clears_caps"], ["ANN-1"])
        self.assertGreater(audit["changes"][1]["score_delta"], 0)

    def test_per_tool_normalization(self):
        checks = all_passing_checks(self.rubric)
        for c in checks:
            if c["id"] == "DSC-1":
                c["result"] = "pass"
                c["score"] = 0.6
        self.write_inputs(checks, [sample_change(["DSC-1"], title="Rewrite tool descriptions")])
        p = run_script(SCORE, str(self.dir))
        self.assertEqual(p.returncode, 0, p.stderr)
        audit = json.loads((self.dir / "mcp-audit.json").read_text(encoding="utf-8"))
        dsc = next(c for c in audit["score"]["categories"] if c["id"] == "DSC")
        dsc1 = next(ch for ch in dsc["checks"] if ch["id"] == "DSC-1")
        self.assertEqual(dsc1["result"], "partial")
        self.assertEqual(dsc1["normalized_from"], "pass")

    def test_rejects_boolean_score_and_line(self):
        checks = all_passing_checks(self.rubric)
        checks[0]["score"] = True
        self.write_inputs(checks, [])
        p = run_script(SCORE, str(self.dir))
        self.assertEqual(p.returncode, 1)
        self.assertIn("score must be a number in [0, 1]", p.stderr)

        checks = all_passing_checks(self.rubric)
        checks[0]["result"] = "fail"
        self.write_inputs(checks, [sample_change([checks[0]["id"]], line=True)])
        p2 = run_script(SCORE, str(self.dir))
        self.assertEqual(p2.returncode, 1)
        self.assertIn("location line must be a positive integer", p2.stderr)

    def test_rejects_uncovered_failure_and_malformed_inputs(self):
        checks = all_passing_checks(self.rubric)
        checks[0]["result"] = "fail"
        self.write_inputs(checks, [])
        p = run_script(SCORE, str(self.dir))
        self.assertEqual(p.returncode, 1)
        self.assertIn("no change addresses it", p.stderr)

        (self.dir / "checks.json").write_text("{broken", encoding="utf-8")
        p2 = run_script(SCORE, str(self.dir))
        self.assertNotEqual(p2.returncode, 0)
        self.assertNotIn("Traceback", p2.stderr)
        self.assertIn("error:", p2.stderr)

        self.write_inputs(["not-an-object"], ["also-not-an-object"])
        p3 = run_script(SCORE, str(self.dir))
        self.assertEqual(p3.returncode, 1)
        self.assertNotIn("Traceback", p3.stderr)


class RubricConsistencyTest(unittest.TestCase):
    def test_rubric_weights_sum_to_100(self):
        rubric = load_rubric()
        total = sum(cat["weight"] for cat in rubric["categories"])
        self.assertEqual(total, 100, f"category weights sum to {total}, expected 100")

    def test_rubric_md_matches_rubric_json(self):
        rubric = load_rubric()
        md = RUBRIC_MD_PATH.read_text(encoding="utf-8")

        md_rows = re.findall(
            r"^\|\s*([A-Z]{3,4}-\d+)\s*\|\s*(\d+)\s*\|\s*(yes|no)\s*\|(.*)$",
            md,
            re.M,
        )
        md_map = {cid: (int(wt), pt == "yes", body) for cid, wt, pt, body in md_rows}
        json_ids = []

        for cat in rubric["categories"]:
            m_cat = re.search(rf"^## {re.escape(cat['id'])}: .*\((\d+)\)\s*$", md, re.M)
            self.assertIsNotNone(m_cat, f"missing category heading for {cat['id']} in RUBRIC.md")
            self.assertEqual(
                int(m_cat.group(1)),
                cat["weight"],
                f"category {cat['id']} weight mismatch between rubric.json and RUBRIC.md",
            )
            for c in cat["checks"]:
                cid = c["id"]
                json_ids.append(cid)
                self.assertIn(cid, md_map, f"{cid} missing from RUBRIC.md")
                wt, pt, body = md_map[cid]
                self.assertEqual(wt, c["weight"], f"{cid} weight mismatch")
                self.assertEqual(pt, c["per_tool"], f"{cid} per_tool mismatch")
                self.assertEqual(bool(c.get("cap")), "**CAP**" in body, f"{cid} CAP marker mismatch")
                mv = re.search(r"Min version (\d{4}-\d{2}-\d{2})", body)
                self.assertEqual(c.get("min_version"), mv.group(1) if mv else None, f"{cid} min_version mismatch")

        self.assertEqual(set(md_map), set(json_ids), "RUBRIC.md has extra check rows not in rubric.json")

    def test_skill_frontmatter_rubric_version_matches_rubric_json(self):
        rubric = load_rubric()
        skill_md = SKILL_MD_PATH.read_text(encoding="utf-8")
        m = re.search(r'^\s*rubric-version:\s*"?([^"\n]+)"?\s*$', skill_md, re.M)
        self.assertIsNotNone(m, "SKILL.md missing metadata.rubric-version")
        self.assertEqual(m.group(1).strip(), rubric["rubric_version"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
