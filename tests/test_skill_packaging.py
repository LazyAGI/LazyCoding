"""Guides must survive a ZIP download or a single-skill checkout."""

import unittest
from pathlib import Path


class SkillPackagingTests(unittest.TestCase):
    def test_standalone_architecture_guides_match_the_source(self):
        skills = Path(__file__).resolve().parents[1] / "skills"
        source = skills / "code-review" / "references"
        for skill, guide in [
            ("code-understanding", "architecture-exploration.md"),
            ("code-understanding", "architecture-rubric.md"),
            ("technical-design-writing", "architecture-rubric.md"),
        ]:
            with self.subTest(skill=skill, guide=guide):
                packaged = skills / skill / "references" / guide
                self.assertFalse(packaged.is_symlink())
                self.assertEqual(packaged.read_bytes(), (source / guide).read_bytes())

    def test_chinese_writing_guide_is_available_to_each_workflow(self):
        skills = Path(__file__).resolve().parents[1] / "skills"
        guide = Path("references/chinese-writing.md")
        expected = (skills / "technical-design-writing" / guide).read_bytes()
        self.assertTrue(expected.strip(), "The shared Chinese writing guide is empty")
        for skill in (
            "technical-design-writing",
            "plan-and-orchestrate",
            "coding",
            "code-understanding",
            "code-review",
        ):
            with self.subTest(skill=skill):
                packaged = skills / skill / guide
                self.assertFalse(packaged.is_symlink())
                self.assertEqual(packaged.read_bytes(), expected)
                entry = (skills / skill / "SKILL.md").read_text(encoding="utf-8")
                self.assertRegex(entry, r"\]\((?:\./)?references/chinese-writing\.md(?:#[^)]*)?\)")
