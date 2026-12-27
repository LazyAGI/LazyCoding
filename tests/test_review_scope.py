"""Exercise repository identity, joint reviews and resumption without network access."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "code-review" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import deepwiki
import review
import review_ledger
import review_measure
import review_scan
from review_identity import host_root, remote_id
from review_project import checkout

DESIGN = {
    "evidence": "jobs.py:1 jobs() returns a new integer constant.",
    "abstraction": "The producer still owns the default.",
    "data_model": "Inputs and result type are stable.",
    "boundaries": "Callers can observe a different value.",
    "evolution": "Existing callers need no signature migration.",
    "complexity": "The implementation remains a constant expression.",
    "consistency": "The sibling providers expose the same integer API.",
}


def git(path, *args):
    return subprocess.check_output(["git", "-C", path, *args], text=True).strip()


class ScopeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.cache = self.root / "cache"
        env = patch.dict(os.environ, XDG_CACHE_HOME=str(self.cache))
        env.start()
        self.addCleanup(env.stop)

    def helper(self, cwd, *args, note=""):
        with (
            checkout(cwd),
            patch.object(sys, "argv", ["review.py", *args]),
            patch.object(sys, "stdin", io.StringIO(note)),
        ):
            return review.main()

    def repo(self, name):
        path = self.root / name
        path.mkdir()
        git(path, "init", "-q")
        git(path, "config", "user.name", "Test")
        git(path, "config", "user.email", "test@example.invalid")
        git(path, "config", "commit.gpgSign", "false")
        git(path, "remote", "add", "origin", f"git@code.invalid:team/{name}.git")
        (path / "jobs.py").write_text("def jobs(): return 1\n")
        git(path, "add", ".")
        git(path, "commit", "-qm", "base")
        return path

    def project(self):
        for name in ("core", "bridge", "app"):
            self.repo(name)
        manifest = self.root / ".lazycoding/project.json"
        manifest.parent.mkdir()
        members = {
            "core": "core",
            "bridge": {"path": "bridge", "depends_on": ["core"]},
            "app": {"path": "app", "depends_on": ["bridge"]},
        }
        manifest.write_text(json.dumps({"id": "demo", "repos": members}))
        for name in ("core", "app"):
            (self.root / name / "jobs.py").write_text("def jobs(): return 2\n")
        return manifest

    def finish_member(self, member):
        run = member["run"]
        self.helper(self.root, "record", run, "arch", note="jobs.py exports jobs()")
        for number in member["pending"]:
            self.helper(self.root, "record", run, str(number), note="Checked jobs() consumers")
        if member["design_pending"]:
            self.helper(self.root, "record", run, "design", note=json.dumps(DESIGN))

    def complete_cycle(self, repo, member):
        run = member["run"]
        self.finish_member(member)
        with patch.object(review_scan, "python_scans", return_value={}):
            result = self.helper(repo, "scan", run)
        self.assertTrue(result["complete"])
        self.assertFalse(self.helper(repo, "status", run)["review_complete"])
        template = self.helper(repo, "show", run, "checklist")["template"]
        for key, value in template.items():
            if isinstance(value, str):
                template[key] = "Checked jobs() callers and defaults"
            elif isinstance(value, dict) and key != "manual":
                template[key] = dict.fromkeys(value, "Confirmed via jobs()")
        template["probes"] = [{"case": "empty queue", "expected": "2", "evidence": "jobs.py:1"}]
        if template["requirements"]:
            missing = {**template, "requirements": {}}
            with self.assertRaisesRegex(ValueError, "requirements"):
                self.helper(repo, "record", run, "coverage", note=json.dumps(missing))
        self.helper(repo, "record", run, "coverage", note=json.dumps(template))
        self.assertTrue(self.helper(repo, "status", run)["review_complete"])
        return result

    def test_cycle_recovery_requires_unchanged_inputs_and_real_evidence(self):
        repo = self.repo("jobs")
        (repo / "jobs.py").write_text("def jobs(): return 2\n")
        (repo / "caller.py").write_text("from jobs import jobs\nprint(jobs())\n")
        plan = self.root / "plan.md"
        plan.write_text("Empty queue")
        options = ["--basis", str(plan), "--require", "empty"]
        original = self.helper(repo, "prepare", "--new-cycle", "demo", "1", *options)
        scan = self.complete_cycle(repo, original)
        log = Path(scan["tools"]["references"]["log"])
        self.assertIn("caller.py", log.read_text())
        args = ["prepare", "--resume-cycle", "demo", "1", *options]
        self.assertTrue(self.helper(repo, *args)["review_complete"])
        new = self.helper(repo, "prepare", "--new-cycle", "demo", "2", *options)
        self.assertEqual(original["cycle"]["snapshot"], new["cycle"]["snapshot"])
        self.assertNotEqual(original["run"], new["run"])
        self.assertEqual(new["pending"], [1, 2])
        self.assertEqual(new["missing_context"], ["arch"])
        log.unlink()
        self.assertFalse(self.helper(repo, *args)["review_complete"])
        (Path(original["run"]) / "scan.json").write_text("{")
        self.assertFalse(self.helper(repo, *args)["scan_complete"])
        plan.write_text("New behavior")
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            self.helper(repo, *args)
        with self.assertRaisesRegex(ValueError, "basis changed"):
            self.helper(repo, "scan", new["run"])

    def test_project_cycle_invalidates_cross_when_member_changes(self):
        self.project()
        state = self.helper(self.root, "prepare", "--new-cycle", "project", "1")
        joint = state["run"]
        for field in ("arch", "contracts", "rules"):
            self.helper(self.root, "record", joint, field, note="jobs API")
        for member in state["repos"].values():
            self.complete_cycle(self.root, member)
        self.helper(self.root, "record", joint, "cross", note="Callers consume jobs()")
        self.assertTrue(self.helper(self.root, "status", joint)["review_complete"])
        core = state["repos"]["core"]["run"]
        self.helper(self.root, "record", core, "1", note="New finding")
        self.assertFalse(self.helper(self.root, "status", joint)["review_complete"])
        (self.root / "core" / "jobs.py").write_text("def jobs(): return 3\n")
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            self.helper(self.root, "prepare", "--resume-cycle", "project", "1")

    def test_cycle_counts_unsplit_ranges_and_deleted_functions(self):
        repo = self.repo("jobs")
        (repo / "jobs.py").unlink()
        (repo / "extra.py").write_text("def task():\n" + "    value = 3\n" * 1250)
        (repo / "broken.py").write_text("def bad(\n")
        state = self.helper(repo, "prepare", "--new-cycle", "jobs", "1")
        plan = self.helper(repo, "show", state["run"], "checklist")
        self.assertEqual(plan["lines"], 1253)
        self.assertEqual(plan["min_probes"], 13)
        self.assertEqual(len(plan["template"]["manual"]), 1)
        self.assertEqual({name.split("/")[1] for name in plan["template"]["functions"]}, {"jobs", "task"})
        self.assertGreater(state["units"], 3)
        (repo / "extra.py").write_text("pass\n")
        with self.assertRaisesRegex(ValueError, "Checkout changed"):
            self.helper(repo, "scan", state["run"])

    def test_collectives_require_asymmetric_input_checks(self):
        repo = self.repo("jobs")
        (repo / "jobs.py").write_text(
            "def jobs(x, enabled):\n"
            "    ready = enabled and x is not None\n"
            "    if ready:\n"
            "        dist.all_gather(x)\n"
        )
        state = self.helper(repo, "prepare", "--new-cycle", "peers", "1")
        plan = self.helper(repo, "show", state["run"], "checklist")
        self.assertEqual(plan["files"]["1"]["communication"], ["RIGHT:4"])
        evidence = plan["template"]
        self.assertEqual(set(evidence["guards"]), {"1/2: enabled", "1/2: x is not None"})
        for key, value in evidence.items():
            if isinstance(value, str):
                evidence[key] = "checked"
        with self.assertRaisesRegex(ValueError, "mixed_inputs"):
            evidence["participants"]["1"]["decisions"] = "x selects all_gather"
            review.validate_coverage(state, evidence)
        evidence["participants"]["1"].update(mixed_inputs="Unequal flags", evidence="One participant waits")
        evidence["files"]["1"] = "jobs.py:4"
        evidence["functions"]["1/jobs"] = "jobs calls all_gather"
        evidence["guards"]["1/2: enabled"] = "The group shares the same setting"
        with self.assertRaisesRegex(ValueError, "x is not None"):
            review.validate_coverage(state, evidence)
        evidence["guards"]["1/2: x is not None"] = "One participant may have no input"
        evidence["probes"] = [{"case": "missing input", "expected": "all skip", "evidence": "one waits"}]
        review.validate_coverage(state, evidence)

    def test_pure_rename_requires_metadata_and_language_scan(self):
        repo = self.repo("jobs")
        git(repo, "mv", "jobs.py", "queue.py")
        state = self.helper(repo, "prepare", "--staged", "--new-cycle", "rename", "1")
        self.assertEqual(state["units"], 0)
        self.assertTrue(state["design_pending"])
        plan = self.helper(repo, "show", state["run"], "checklist")
        self.assertEqual(plan["template"]["metadata"], {"1": ""})
        with patch.object(review_scan, "python_scans", return_value={}) as scan:
            self.helper(repo, "scan", state["run"])
            self.assertEqual(scan.call_args.args[1], ["queue.py"])
        (repo / "queue.py").write_text("pass\n")
        with self.assertRaisesRegex(ValueError, "matching the index"):
            self.helper(repo, "scan", state["run"])
        self.assertFalse(self.helper(repo, "status", state["run"])["scan_complete"])

    def test_snapshot_preserves_index_moves_and_untracked_lines(self):
        repo = self.repo("jobs")
        start, end = self.root / "start", self.root / "end"
        with checkout(repo):
            (repo / "extra.py").write_text("answer = 1\n")
            git(repo, "add", "extra.py")
            (repo / "extra.py").write_text("answer = 2\n")
            review_measure.snapshot(start)
            (repo / "jobs.py").rename(repo / "other.py")
            (repo / "extra.py").unlink()
            (repo / "test_f.cpp").write_text("void test() {}\n")
            review_measure.snapshot(end)
        self.assertIn("answer = 1", (start / "index.patch").read_text())
        self.assertEqual((start / "files" / "extra.py").read_text(), "answer = 2\n")
        git(self.root, "clone", "-q", str(repo), "recovered")
        recovered = self.root / "recovered"
        git(recovered, "apply", "--cached", "--binary", str(start / "index.patch"))
        for source in (start / "files").iterdir():
            (recovered / source.name).write_bytes(source.read_bytes())
        self.assertEqual(git(recovered, "show", ":extra.py"), "answer = 1")
        self.assertEqual((recovered / "extra.py").read_text(), "answer = 2\n")
        result = review_measure.compare(start, end, {})
        self.assertEqual(result["moves"], {"jobs.py": "other.py"})
        self.assertEqual(result["groups"]["test"]["C/C++"]["added"], 1)
        self.assertEqual(result["source"], {"added": 1, "deleted": 1, "net": 0})
        (start / "files" / "extra.py").write_text("changed")
        with self.assertRaisesRegex(ValueError, "Snapshot changed"):
            review_measure.compare(start, end, {})

    def test_ledger_tracks_reopened_decisions_and_retries(self):
        report = self.root / "report.json"
        defect = {"problem": "Incorrect value", "severity": "medium", "category": "correctness",
                  "file": "jobs.py", "line": 2, "suggestion": "Fix it", "evidence": "Expected 2"}
        report.write_text(json.dumps({"issues": [defect, dict(defect, line=10)]}))
        ledger = self.root / "task.json"

        def run(*args, events=None):
            with (
                patch.object(sys, "argv", ["ledger", str(ledger), *map(str, args)]),
                patch.object(sys, "stdin", io.StringIO(json.dumps(events))),
            ):
                return review_ledger.main()

        def event(action, revision="v1", **kwargs):
            return {"id": "1.1/local/1", "action": action, "revision": revision, "evidence": action, **kwargs}

        args = ["ingest", "--report", report, "--cycle", 1, "--round", 1, "--revision", "v1"]
        self.assertEqual(run(*args), run(*args))
        original = report.read_text()
        report.write_text(json.dumps({"issues": []}))
        with self.assertRaisesRegex(ValueError, "different input"):
            run(*args)
        report.write_text(original)
        decisions = [event("reject", counterevidence="Guard at entry"),
                     event("duplicate", id="1.1/local/2", related="1.1/local/1")]
        self.assertEqual(run("apply", events=decisions), run("apply", events=decisions))
        self.assertEqual(run("status", "--cycle", 1, "--target", 4)["depth"]["shortfall"], 4)
        with self.assertRaises(ValueError):
            run("apply", events=[event("reopen")])
        self.assertTrue(run("status")["rounds"]["1.1"]["round_complete"])
        failed = [event("reopen", new_evidence="Other caller bypasses guard"),
                  event("confirm", counterevidence="Only first path guarded"),
                  event("fix", "v2", patch="p1", before="v1"), event("failed", "v2")]
        self.assertFalse(run("apply", events=failed)["rounds"]["1.1"]["round_complete"])
        with self.assertRaisesRegex(ValueError, "retry_reason"):
            run("apply", events=[event("verify", "v2")])
        finish = ["finish", "--cycle", 1, "--revision", "v3", "--checks", "logs",
                  "--regression", "tests", "--patch-review", "diff"]
        with self.assertRaises(ValueError):
            run(*finish)
        run("apply", events=[event("fix", "v3", patch="p2", before="v2"), event("verify", "v3")])
        run(*finish)
        acceptance = ["accept", "--cycles", 1, "--acceptance", "all", "--scans", "ok", "--revision"]
        with self.assertRaises(ValueError):
            run(*acceptance, "v2")
        self.assertTrue(run(*acceptance, "v3")["accepted"])
        self.assertEqual(run("status", "--cycle", 1, "--target", 4)["depth"]["candidates"], 1)
        run("export", self.root, "--cycle", 1, "--round", 1)
        self.assertEqual(len(json.loads((self.root / "mapping.json").read_text())), 2)
        self.assertEqual(json.loads((self.root / "review.json").read_text())["stats"]["normal"], 1)
        report.write_text(json.dumps({"issues": [dict(defect, line=55)]}))
        run("ingest", "--report", report, "--cycle", 2, "--round", 1, "--revision", "v3")
        repeated = event("duplicate", "v3", id="2.1/local/1", related="1.1/local/1")
        second = run("apply", events=[repeated])
        self.assertEqual(second["distinct"], 1)
        self.assertTrue(second["rounds"]["2.1"]["round_complete"])
        self.assertFalse(run("apply", events=[event("reopen", "v4", new_evidence="Regression")])["accepted"])
        self.assertFalse(run("status")["rounds"]["2.1"]["round_complete"])

    def test_design_requires_context_and_current_unit_evidence(self):
        repo = self.repo("jobs")
        (repo / "jobs.py").write_text("def jobs(): return 2\n")
        run = self.helper(repo, "prepare")["run"]
        with self.assertRaisesRegex(ValueError, "arch"):
            self.helper(repo, "record", run, "1", note="Checked")
        self.helper(repo, "record", run, "arch", note="jobs.py exports jobs()")
        with self.assertRaisesRegex(ValueError, "outstanding"):
            self.helper(repo, "record", run, "design", note=json.dumps(DESIGN))
        self.helper(repo, "record", run, "1", note="Changed default")
        incomplete = self.helper(repo, "status", run)
        self.assertEqual(incomplete["pending"], [])
        self.assertTrue(incomplete["design_pending"])
        self.assertFalse(incomplete["complete"])
        for bad in ({}, dict(DESIGN, evidence=" "), dict(DESIGN, data_model=False)):
            with self.assertRaises(ValueError):
                self.helper(repo, "record", run, "design", note=json.dumps(bad))
        self.helper(repo, "record", run, "design", note=json.dumps(DESIGN))
        self.assertTrue(self.helper(repo, "prepare")["complete"])
        saved = self.helper(repo, "show", run, "findings")
        self.assertEqual(saved["design"], DESIGN)
        Path(saved["design_checkpoint"]).write_text('{"evidence": "partial"}')
        self.assertFalse(self.helper(repo, "status", run)["complete"])
        self.helper(repo, "record", run, "design", note=json.dumps(DESIGN))
        self.helper(repo, "record", run, "1", note="Found another caller")
        revised = self.helper(repo, "show", run, "findings")
        self.assertFalse(revised["complete"])
        self.assertTrue(revised["design_pending"])
        self.assertIsNone(revised["design"])

    def test_render_checks_context_even_without_hunks(self):
        repo = self.repo("jobs")
        git(repo, "mv", "jobs.py", "tasks.py")
        git(repo, "commit", "-qm", "rename")
        state = self.helper(repo, "prepare", "--commit", "HEAD")
        self.assertEqual(state["pending"], [])
        self.assertTrue(state["metadata"])
        run = state["run"]
        report = self.root / "report.json"
        with self.assertRaisesRegex(ValueError, "arch"):
            self.helper(repo, "render", run, str(report))
        self.helper(repo, "record", run, "arch", note="jobs.py exports jobs()")
        with self.assertRaisesRegex(ValueError, "design"):
            self.helper(repo, "render", run, str(report))

    def test_incomplete_cached_notes_can_be_reviewed_again(self):
        repo = self.repo("jobs")
        (repo / "jobs.py").write_text("def jobs(): return 2\n")
        state = self.helper(repo, "prepare")
        run = state["run"]
        self.finish_member(state)
        reviewed = self.helper(repo, "show", run, "findings")
        unit = Path(run) / reviewed["checkpoint"] / "review-1.json"
        for contents in ('""', 'null', '{'):
            with self.subTest(contents=contents):
                unit.write_text(contents)
                self.assertEqual(self.helper(repo, "prepare")["pending"], [1])
                self.assertNotIn("previous_findings", self.helper(repo, "show", run, "1"))
                with self.assertRaisesRegex(ValueError, "outstanding"):
                    self.helper(repo, "record", run, "design", note=json.dumps(DESIGN))
        self.helper(repo, "record", run, "1", note="Rechecked callers")
        self.assertTrue(self.helper(repo, "status", run)["design_pending"])
        Path(state["index"]).with_name("architecture.json").write_text("{")
        self.assertEqual(self.helper(repo, "prepare")["missing_context"], ["arch"])
        self.assertIn("references", self.helper(repo, "show", run, "arch"))
        self.finish_member(self.helper(repo, "prepare"))
        self.assertTrue(self.helper(repo, "status", run)["complete"])

    def test_joint_checkpoints_follow_transitive_changes_and_notes(self):
        self.project()
        state = self.helper(self.root / "core", "prepare")
        joint = state["run"]
        self.assertIn("/projects/demo/reviews/", joint)
        self.assertEqual(state["pending"], {"core": [1], "app": [1]})
        self.assertEqual(state["repos"]["bridge"]["units"], 0)
        with self.assertRaisesRegex(ValueError, "outstanding"):
            self.helper(self.root, "record", joint, "cross", note="premature")
        for key in ("arch", "contracts", "rules"):
            self.helper(self.root, "record", joint, key, note=key)
        for member in state["repos"].values():
            self.finish_member(member)
        self.helper(self.root, "record", joint, "cross", note="Checked consumers")
        resumed = self.helper(self.root, "prepare")
        self.assertEqual(resumed["run"], joint)
        self.assertFalse(resumed["cross_pending"])
        findings = self.helper(self.root, "show", joint, "findings")["findings"]
        self.assertEqual(findings["cross"], "Checked consumers")
        self.assertEqual(findings["repos"]["app"]["review-1"], "Checked jobs() consumers")

        self.helper(self.root, "record", state["repos"]["app"]["run"], "1", note="Updated evidence")
        self.assertTrue(self.helper(self.root, "status", joint)["cross_pending"])
        with self.assertRaisesRegex(ValueError, "app"):
            self.helper(self.root, "record", joint, "cross", note="premature")
        self.helper(self.root, "record", state["repos"]["app"]["run"], "design", note=json.dumps(DESIGN))
        self.helper(self.root, "record", joint, "cross", note="Rechecked")
        self.helper(self.root, "record", joint, "contracts", note="Revised contract")
        self.assertTrue(self.helper(self.root, "status", joint)["cross_pending"])
        (self.root / "app/jobs.py").write_text("def jobs(): return 3\n")
        changed = self.helper(self.root, "prepare")
        self.assertEqual(changed["pending"], {"app": [1]})
        self.assertEqual(changed["missing_context"], [])
        (self.root / "app/jobs.py").write_text("def jobs(): return 2\n")
        (self.root / "core/jobs.py").write_text("def jobs(): return 4\n")
        changed = self.helper(self.root, "prepare")
        self.assertNotEqual(changed["run"], joint)
        self.assertTrue(changed["cross_pending"])
        self.assertEqual(changed["pending"], {"core": [1], "app": [1]})

    def test_joint_review_guards_context_members_and_rendering(self):
        self.project()
        repo = self.root / "core"
        git(repo, "commit", "-qam", "change")
        state = self.helper(repo, "prepare", "--commit", "HEAD")
        joint = state["run"]
        core = state["repos"]["core"]
        self.finish_member(core)
        self.finish_member(state["repos"]["app"])
        for key in ("arch", "contracts", "rules"):
            with self.assertRaisesRegex(ValueError, key):
                self.helper(self.root, "record", joint, "cross", note="premature")
            self.helper(self.root, "record", joint, key, note=key)
        with self.assertRaisesRegex(ValueError, "bridge"):
            self.helper(self.root, "record", joint, "cross", note="premature")
        self.assertFalse(state["repos"]["bridge"]["design_pending"])
        self.finish_member(state["repos"]["bridge"])
        report = self.root / "report.json"
        info = {"base_sha": core["base_sha"], "head_sha": core["head_sha"], "summary": "Reviewed"}
        report.write_text(json.dumps({"pr_info": info, "issues": [], "limitations": ["Static only"]}))
        render = ("render", core["run"], str(report))
        with self.assertRaisesRegex(ValueError, "--joint"):
            self.helper(repo, *render)
        with self.assertRaisesRegex(ValueError, "does not include"):
            self.helper(repo, *render, "--joint", self.helper(repo, "prepare")["run"])
        with self.assertRaisesRegex(ValueError, "cross-repository"):
            self.helper(repo, *render, "--joint", joint)
        self.helper(self.root, "record", joint, "cross", note="Checked bridge and app")
        self.assertTrue(self.helper(self.root, "status", joint)["complete"])
        draft = self.helper(repo, *render, "--joint", joint)
        self.assertIn("Static only", draft["payloads"][0]["body"])
        checkpoint = Path(self.helper(repo, "status", joint)["checkpoint"])
        for contents in ('{"cross": " "}', '{}', '{'):
            with self.subTest(contents=contents):
                checkpoint.write_text(contents)
                broken = self.helper(repo, "show", joint, "findings")
                self.assertFalse(broken["complete"])
                self.assertIsNone(broken["findings"]["cross"])
                with self.assertRaisesRegex(ValueError, "cross-repository"):
                    self.helper(repo, *render, "--joint", joint)
                self.helper(repo, "record", joint, "cross", note="Rechecked consumers")
                self.assertTrue(self.helper(repo, "status", joint)["complete"])
        revised = dict(DESIGN, boundaries="Bridge rejects the new default.")
        self.helper(repo, "record", core["run"], "design", note=json.dumps(revised))
        with self.assertRaisesRegex(ValueError, "cross-repository"):
            self.helper(repo, *render, "--joint", joint)

    def test_read_only_unit_and_member_specific_comparisons(self):
        manifest = self.project()
        state = self.helper(self.root, "prepare", "--read-only", "--unit", "2")
        self.assertEqual((state["unit_count"], state["member"], state["member_unit"]), (2, "app", 1))
        git(self.root / "core", "commit", "-qam", "change")
        state = self.helper(
            self.root,
            "prepare",
            "--read-only",
            "--project",
            str(manifest),
            "--compare",
            "core",
            "HEAD~1",
            "HEAD",
            "--compare",
            "bridge",
            "HEAD",
            "HEAD",
        )
        self.assertEqual(state["repos"]["core"]["unit_count"], 1)
        self.assertEqual(state["repos"]["bridge"]["scope"], "branch")
        self.assertEqual(state["repos"]["app"]["scope"], "context")
        self.assertEqual(state["repos"]["app"]["units"], [])
        self.assertFalse(self.cache.exists())
        with self.assertRaisesRegex(ValueError, "--member"):
            self.helper(self.root, "prepare", "--commit", "HEAD")

    def test_sibling_fork_reuses_project_member_but_unrelated_owner_does_not(self):
        manifest = self.project()
        baseline = self.helper(self.root, "prepare")["repos"]["core"]
        git(self.root, "clone", "-q", "core", "fork")
        fork = self.root / "fork"
        git(fork, "remote", "set-url", "origin", "ssh://git@code.invalid/me/core.git")
        single = self.helper(fork, "prepare")
        self.assertEqual(single["repo_id"], "code.invalid/me/core")
        self.assertNotIn("/projects/", single["run"])
        git(fork, "remote", "add", "upstream", "https://code.invalid/team/core.git")
        member = self.helper(fork, "prepare")["repos"]["core"]
        self.assertEqual(member["path"], str(fork))
        self.assertEqual(member["index"], baseline["index"])
        self.assertEqual(member["source"], single["repo_id"])
        self.assertNotEqual(member["run"], baseline["run"])
        data = json.loads(manifest.read_text())
        data["repos"]["core"] = {"path": "absent", "upstream": "code.invalid/team/core"}
        manifest.write_text(json.dumps(data))
        self.assertEqual(self.helper(fork, "prepare")["repos"]["core"]["index"], baseline["index"])
        data["id"] = "other"
        manifest.write_text(json.dumps(data))
        self.assertNotEqual(self.helper(fork, "prepare")["repos"]["core"]["index"], member["index"])

    def test_fork_pr_uses_upstream_history_and_exact_draft_target(self):
        path = self.repo("lib")
        git(path, "remote", "set-url", "origin", "git@github.com:dev/lib.git")
        base = git(path, "rev-parse", "HEAD")
        (path / "jobs.py").write_text("def jobs(): return 3\n")
        git(path, "commit", "-qam", "change")
        head = git(path, "rev-parse", "HEAD")
        report = self.root / "report.json"
        report.write_text(
            json.dumps({"pr_info": {"base_sha": base, "head_sha": head, "summary": "OK"}, "issues": []})
        )

        def pull(_, resource):
            return {
                "base": {"repo": {"full_name": resource.split("/pulls/")[0][6:]}, "sha": base},
                "head": {"repo": {"full_name": "dev/lib"}, "sha": head},
            }

        with (
            patch("review.gh", side_effect=pull),
            patch("review_identity.host_root", return_value="github.com/team/lib"),
            patch("review.history", return_value=None) as history,
        ):
            fork = self.helper(path, "prepare", "--pr", "dev/lib#7")
            history.assert_called_with(review.cache_root(), "team/lib", None, 5)
            upstream = self.helper(path, "prepare", "--pr", "team/lib#7")
            history.assert_called_with(review.cache_root(), "team/lib", 7, 5)
            self.assertEqual(fork["index"], upstream["index"])
            self.assertNotEqual(fork["run"], upstream["run"])
            self.finish_member(fork)
            draft = self.helper(path, "render", fork["run"], str(report))
            self.assertEqual(draft["pr"], "dev/lib#7")
            self.assertEqual(self.helper(path, "status", upstream["run"])["pending"], [1])

    def test_local_fork_can_reuse_rules_with_offline_upstream(self):
        path = self.repo("lib")
        git(path, "config", "lazycoding.upstream", "github.com/Team/Lib")
        with patch("review_context.gh", return_value=[]):
            sample = review.history(review.cache_root(), "team/lib", None, 5)
        review.save(sample.with_name("rules.json"), "Test retries")
        with patch("review_identity.host_root", side_effect=AssertionError("Unexpected remote lookup")):
            local = self.helper(path, "prepare")
            self.assertEqual(local["repo_id"], "github.com/team/lib")
            self.assertEqual(self.helper(path, "show", local["run"], "rules"), "Test retries")
            self.assertIsNone(self.helper(path, "prepare", "--history", "0")["history"])
            self.helper(path, "record", local["run"], "arch", note="jobs.py exports jobs()")
            self.assertTrue(self.helper(path, "status", local["run"])["complete"])
            sample.with_name("rules.json").unlink()
            incomplete = self.helper(path, "status", local["run"])
            self.assertEqual(incomplete["missing_context"], ["rules"])
            self.assertFalse(incomplete["complete"])

    def test_fork_metadata_and_remote_normalization(self):
        self.assertEqual(remote_id("https://user:secret@GitHub.com/A/B.git?token=ignored"), "github.com/a/b")
        self.assertEqual(remote_id("ssh://git@code.invalid/group/sub/lib.git"), "code.invalid/group/sub/lib")
        info = {
            "full_name": "dev/lib",
            "fork": True,
            "source": {"full_name": "team/lib"},
            "parent": {"full_name": "other/lib"},
        }
        with patch("subprocess.check_output", return_value=json.dumps(info)):
            self.assertEqual(host_root("github.com/dev/lib"), "github.com/team/lib")
        chain = [
            {
                "path_with_namespace": "dev/lib",
                "forked_from_project": {"path_with_namespace": "team/sub/lib"},
            },
            {"path_with_namespace": "team/sub/lib"},
        ]
        with patch("subprocess.check_output", side_effect=map(json.dumps, chain)) as api:
            self.assertEqual(host_root("gitlab.example/dev/lib"), "gitlab.example/team/sub/lib")
            self.assertEqual(api.call_args.args[0][-1], "projects/team%2Fsub%2Flib")

    def test_deepwiki_shares_only_public_upstream_context(self):
        public = {"full_name": "team/lib", "visibility": "public"}
        fork = {"full_name": "dev/lib", "visibility": "public", "source": public}
        with (
            patch("deepwiki.gh", side_effect=[fork, public, dict(fork, visibility="private")]),
            patch("deepwiki.query", new_callable=AsyncMock, return_value="overview") as query,
        ):
            self.assertFalse(deepwiki.lookup("dev/lib", "")["cached"])
            self.assertTrue(deepwiki.lookup("team/lib", "")["cached"])
            with self.assertRaisesRegex(ValueError, "public"):
                deepwiki.lookup("dev/lib", "")
            query.assert_awaited_once_with("team/lib", "")


if __name__ == "__main__":
    unittest.main()
