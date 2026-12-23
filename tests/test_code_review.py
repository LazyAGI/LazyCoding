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
from review_output import render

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
