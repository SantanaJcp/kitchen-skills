"""Check the written contract. Replay tests/corpus/continuity.md to assess actual behavior."""
import unittest
from pathlib import Path


SKILLS = Path(__file__).resolve().parents[1] / "skills"


class ContinuityTests(unittest.TestCase):
    def test_handoff_preserves_limited_approval_even_without_chat_access(self):
        brief = (SKILLS / "handoff/SKILL.md").read_text(encoding="utf-8")
        writer, _, receiver = brief.partition("## For the receiving agent")
        self.assertIn("private directory outside the workspace", writer)
        self.assertIn("verbatim excerpt", writer)
        self.assertIn("Omit sensitive values", writer)
        self.assertRegex(writer, r"partial approval, .*limiting words.*open decision")
        self.assertNotIn("without asking anyone anything", writer)
        self.assertRegex(writer, r"authorized step.*none remains.*blocker")
        self.assertIn("Include these instructions in the handoff", receiver)
        self.assertIn("current request and permissions", receiver)
        self.assertRegex(receiver, r"no task accompanies this note.*wait")
        self.assertIn("cited owner messages and later corrections", receiver)

    def test_focus_survives_the_status_shortcut_and_does_not_resume_execution(self):
        skill = (SKILLS / "catch-me-up/SKILL.md").read_text(encoding="utf-8")
        common, _, paths = skill.partition("## Recover focus on request")
        focus, _, status = paths.partition("## Status")
        self.assertIn("read-only", common)
        self.assertIn("Otherwise skip to Status", focus)
        self.assertIn("even if nothing new happened", focus)
        self.assertIn("cited source and later corrections", focus)
        self.assertRegex(focus, r"settling that exact question.*pending.*same topic")
        self.assertRegex(focus, r"original is unavailable.*approval unknown")
        self.assertIn("Stop here for focus alone", focus)
        self.assertIn("If nothing happened either, say so and stop", status)
