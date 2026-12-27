"""Offline regression checks for the Codex review helper."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "code-review" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from review_diff import batches, parse_patch
from review_measure import score
from review_output import render
from review_scan import cpp_scans, execute

PATCH = """diff --git a/report file.py b/report file.py
--- a/report file.py
+++ b/report file.py
@@ -4,3 +4,4 @@
 before
-old
+first
+second
 after
@@ -25 +26 @@
-removed
+added
\\ No newline at end of file
"""


class ReviewDiffTests(unittest.TestCase):
    def test_same_location_distinct_evidence_and_more_than_one_page(self):
        issue = {"file": "report file.py", "side": "RIGHT", "line": 5,
                 "severity": "normal", "category": "correctness", "problem": "bad value",
                 "suggestion": "Validate the input"}
        issues = [dict(issue, id=i, evidence=f"caller{i} fails") for i in range(1, 33)]
        issues.append(dict(issues[0], id=33, line=300))
        result = render(parse_patch(PATCH)[0], {"issues": issues, "pr_info": {"summary": "Check"}}, "head")
        self.assertEqual([len(p["comments"]) for p in result["payloads"]], [30, 2])
        self.assertIn("300", result["payloads"][0]["body"])
        self.assertIn("#33", result["warnings"][0])
        self.assertEqual(result["placements"][-1], {"id": 33, "page": 1, "body": True})
        self.assertEqual(result["placements"][30], {"id": 31, "page": 2, "comment": 1})

    def test_measure_unknown_controls_and_paired_losses(self):
        results = score({
            "positive": ["a", "b", "c"], "negative": ["x", "y", "z"],
            "cases": {"one": ["a"], "two": ["b", "c"]},
            "runs": {
                "before": {"hits": ["a", "a"], "false_alarms": [], "unknown": ["x", "y", "z"]},
                "after": {"hits": ["b", "c"], "false_alarms": ["x"], "unknown": ["y"],
                          "stages": {"candidates": ["a", "b", "c"], "confirmed": ["b", "c"],
                                     "visible": ["b", "c"]}},
            },
        })
        self.assertIsNone(results["before"]["fpr"])
        self.assertEqual(results["after"]["fpr"], 0.5)
        self.assertEqual(results["after"]["recall"], 2 / 3)
        self.assertEqual(results["after"]["macro_recall"], 0.5)
        self.assertEqual(results["after"]["lost"], ["a"])
        self.assertEqual(results["after"]["stages"]["confirmed"]["lost"], ["a"])
        self.assertEqual(results["after"]["gained"], ["b", "c"])

    def test_scan_distinguishes_findings_from_missing_units_and_tools(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "changed.cpp"
            path.write_text("void foo() {}")
            db = root / "compile_commands.json"
            db.write_text(json.dumps([{"directory": str(root), "file": "other.cpp"}]))
            result = cpp_scans(root, db, [str(path)])
            self.assertEqual(result["cpp"]["missing"], [str(path)])
            self.assertFalse(execute(root, "missing", [str(root / "missing")])["ok"])
            tool = [sys.executable, "-c", "print('warning')\nraise SystemExit(3)"]
            self.assertTrue(execute(root, "findings", tool, (0, 3))["ok"])
            self.assertFalse(execute(root, "failure", tool)["ok"])

    def test_merge_disjoint_hunks_and_check_original_positions(self):
        hunks, _ = parse_patch(PATCH)
        units = list(batches(hunks, 500))
        self.assertEqual(len(units), 1)
        self.assertIn("25      - -removed", units[0]["diff"])
        self.assertIn("-     26 +added", units[0]["diff"])

        issue = {
            "id": 1,
            "file": "report file.py",
            "start_line": 5,
            "line": 6,
            "side": "RIGHT",
            "category": "correctness",
            "severity": "normal",
            "problem": "wrong output",
            "suggestion": "Use both rows.",
            "replacement": {"original": "first\nsecond", "code": "both"},
        }
        issues = [
            issue,
            dict(issue, id=2),
            dict(issue, id=3, start_line=None, line=25, side="LEFT"),
            dict(issue, id=4, start_line=26, line=26),  # stale original
            dict(issue, id=5, line=26),  # crosses hunks
            dict(issue, id=6, start_line=None, line=99),
        ]
        result = render(hunks, {"issues": issues, "pr_info": {"summary": "Review"}}, "head")
        (payload,) = result["payloads"]
        right, left, stale = payload["comments"]
        self.assertEqual((right["start_line"], right["line"], right["start_side"]), (5, 6, "RIGHT"))
        self.assertIn("```suggestion\nboth\n```", right["body"])
        self.assertEqual((left["side"], left["line"]), ("LEFT", 25))
        for comment in (left, stale):
            self.assertNotIn("```suggestion", comment["body"])
            self.assertIn("Use both rows.", comment["body"])
        self.assertEqual(payload["body"].count("wrong output"), 2)
        self.assertEqual(len(result["warnings"]), 5)
        self.assertEqual(result["placements"][1], {"id": 2, "duplicate_of": 1})

    def test_overlap_preserves_every_line_including_a_long_one(self):
        patch = "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -0,0 +1,1600 @@\n"
        rows = ["+" + str(i) for i in range(1, 1601)]
        hunks, _ = parse_patch(patch + "\n".join(rows))
        first, second = batches(hunks, 60000)
        self.assertEqual(first["diff"].splitlines()[-30:], second["diff"].splitlines()[1:31])

        rows[14] += "x" * 1000
        hunks, _ = parse_patch(patch + "\n".join(rows))
        windows = list(batches(hunks, 512))
        numbers = set()
        for window in windows:
            data = window["diff"].splitlines()[1:]
            self.assertTrue(len(window["diff"]) <= 512 or len(data) == 1)
            for row in data:
                _, number, raw = row.split()
                numbers.add(int(number))
                self.assertEqual(raw, rows[int(number) - 1])
        self.assertEqual(numbers, set(range(1, 1601)))


class CheckpointTests(unittest.TestCase):
    def test_resume_is_bound_to_notes_and_worktree(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            repo.mkdir()
            env = dict(os.environ, XDG_CACHE_HOME=temp)

            def git(*args):
                subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

            def helper(*args, note=""):
                result = subprocess.check_output(
                    [sys.executable, "-B", SCRIPTS / "review.py", *args],
                    cwd=repo,
                    env=env,
                    input=note,
                    text=True,
                )
                return json.loads(result)

            git("init", "-q")
            source = repo / "jobs.py"
            source.write_text("def submit(count: int):\n    return count\n")
            git("add", "jobs.py")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "commit.gpgSign=false",
                "commit",
                "-qm",
                "base",
            )
            source.write_text("def submit(count: int):\n    return count + 1\n")
            run = helper("prepare")["run"]
            helper("record", run, "arch", note="jobs.py owns job submission")
            unit = helper("show", run, "1")
            self.assertIn("def submit(count: int)", unit["baseline_api"][0])
            self.assertIn("jobs.py", unit["arch"])
            helper("record", run, "1", note="Count mismatch")
            self.assertEqual(helper("prepare")["pending"], [])
            helper("record", run, "arch", note="Revised contract")
            self.assertEqual(helper("status", run)["pending"], [1])
            source.write_text("def submit(count: int):\n    return count + 2\n")
            updated = helper("prepare")
            self.assertNotEqual(updated["run"], run)
            self.assertEqual(updated["missing_context"], [])
            self.assertEqual(updated["pending"], [1])


if __name__ == "__main__":
    unittest.main()
