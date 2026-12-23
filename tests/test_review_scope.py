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
from review_identity import host_root, remote_id
from review_project import checkout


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
        for name, member in state["repos"].items():
            self.helper(self.root, "record", member["run"], "arch", note=name)
            for number in member["pending"]:
                self.helper(self.root, "record", member["run"], str(number), note=name)
        self.helper(self.root, "record", joint, "cross", note="Checked consumers")
        resumed = self.helper(self.root, "prepare")
        self.assertEqual(resumed["run"], joint)
        self.assertFalse(resumed["cross_pending"])
        findings = self.helper(self.root, "show", joint, "findings")["findings"]
        self.assertEqual(findings["cross"], "Checked consumers")
        self.assertEqual(findings["repos"]["app"]["review-1"], "app")

        self.helper(self.root, "record", state["repos"]["app"]["run"], "1", note="Updated evidence")
        self.assertTrue(self.helper(self.root, "status", joint)["cross_pending"])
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
            self.helper(path, "record", fork["run"], "1", note="Checked")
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
