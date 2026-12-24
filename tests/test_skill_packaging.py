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
