"""second-opinion's contract: reviewers search wide, the lead verifies each candidate and requires change only for confirmed material harm."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "second-opinion" / "SKILL.md"
CHEF = SKILL.parent / ".." / "chef-mode"
HEADING = re.compile(r"^## \d+\. .+? \(`([a-z-]+)`\)\s*$", re.MULTILINE)
MATERIAL = ("major functional failure", "serious security risk", "data loss", "significant performance regression")


class ReviewContract(unittest.TestCase):
    def setUp(self):
        self.text = SKILL.read_text(encoding="utf-8")
        body = self.text.split("\n## 2. ", 1)[1]
        self.prompt = re.search(r"```\n(.*?)```", body, re.DOTALL).group(1)
        self.adjudication = self.text.split("\n## 3. ", 1)[1].split("\n## Reply", 1)[0]
        self.reply = self.text.split("\n## Reply", 1)[1]

    def line_with(self, text: str, marker: str) -> str:
        lines = [line for line in text.splitlines() if marker in line]
        self.assertTrue(lines, f"no line carries {marker}")
        return lines[0]

    def test_reviewer_prompt_keeps_broad_search_and_three_lenses(self):
        for lens in ("Skeptic:", "Architect:", "Minimalist:"):
            with self.subTest(lens=lens):
                self.assertIn(lens, self.prompt, "all three lenses stay in the one reviewer prompt")
        skeptic = self.line_with(self.prompt, "- Skeptic:")
        self.assertIn("callers", skeptic, "the Skeptic traces callers beyond the diff")
        self.assertIn("pass on broken behavior", skeptic, "the Skeptic hunts tests that pass falsely")
        self.assertRegex(self.prompt, r"report every credible defect.*minor ones included", "reviewers report minor candidates too")
        self.assertNotRegex(self.prompt, r"(?i)\bomit\b.*\bP[23]\b|CHECK only when", "a selective reviewer filter lost real failures in the pilot")
        self.assertRegex(self.prompt, r"\"no findings\" and the scope you examined", "a clean review still names its scope")

    def test_reviewer_prompt_points_at_catalog_without_copying_it(self):
        ids = set(HEADING.findall((CHEF / "PRINCIPLES.md").read_text(encoding="utf-8")))
        mode = (CHEF / "SKILL.md").read_text(encoding="utf-8").split("## Principles\n", 1)[1].split("\n## ", 1)[0]
        themes = set(re.findall(r"^- `([a-z-]+)` ", mode, re.MULTILINE))
        self.assertEqual((len(ids), len(themes)), (37, 13))
        self.assertIn("37 ids under 13 themes", self.prompt)
        self.assertIn("../chef-mode/PRINCIPLES.md", self.prompt)
        named = set(re.findall(r"`([a-z-]+)`", self.prompt))
        self.assertEqual(named & ids, themes, "name the themes and point to the catalog for the other IDs")
        self.assertRegex(self.prompt, r"most specific principle id", "findings cite the narrowest id")

    def test_lead_checks_each_candidate_before_requiring_change(self):
        steps = re.findall(r"^\s+\d+\. \*\*([A-Za-z ]+):\*\*", self.adjudication, re.MULTILINE)
        self.assertEqual(steps, ["Reachable flow", "Precondition", "Evidence", "Harm", "Scope"])
        self.assertRegex(self.adjudication, r"one missing fact.*credible severe candidate.*smallest authorized check",
                         "a grave gap is settled by the smallest authorized check")
        self.assertRegex(self.adjudication, r"no authorized check can settle it.*Limits.*`BLOCKED`", "an unsettled severe candidate is never green")

    def test_duplicates_merge_and_original_severity_survives(self):
        self.assertRegex(self.adjudication, r"Merge duplicates across reviewers into one candidate")
        self.assertRegex(self.adjudication, r"keep each reviewer's original severity.*disposition with its reason")
        for disposition in ("`confirmed`", "`raised`", "`lowered`", "`dismissed`"):
            with self.subTest(disposition=disposition):
                self.assertIn(disposition, self.adjudication)

    def test_only_confirmed_material_harm_requires_change(self):
        act_on = self.line_with(self.adjudication, "**Act on**")
        self.assertIn("confirmed material harm only", act_on)
        for harm in MATERIAL:
            with self.subTest(harm=harm):
                self.assertIn(harm, act_on)
        self.assertNotIn("**Consider**", self.text, "no optional bucket that turns opinions into work")
        self.assertRegex(self.adjudication, r"create no work: style, preference, and speculation never become a task")

    def test_pending_requirements_stay_separate_and_never_pass(self):
        pending = self.line_with(self.adjudication, "**Pending:**")
        self.assertIn("unmet explicit requirements", pending)
        self.assertIn("missing mandatory tests or evidence", pending)
        self.assertIn("never `PASS`", pending)
        self.assertRegex(self.reply, r"Never upgrade [^.]*`Pending`[^.]* to `PASS`")

    def test_owner_sees_material_and_audit_detail_lives_apart(self):
        owner = self.line_with(self.reply, "**Owner reply**")
        self.assertRegex(owner, r"Verdict; Act on; Pending; Decide; Limits")
        for detail in ("Noted", "Dismissed", "original severity", "reviewers run"):
            with self.subTest(detail=detail):
                self.assertNotIn(detail, owner, "audit detail stays out of the owner's reply")
        ledger = self.line_with(self.reply, "**Audit ledger**")
        for detail in ("original severity", "disposition and reason", "Noted", "Dismissed", "reviewers run"):
            with self.subTest(ledger=detail):
                self.assertIn(detail, ledger)
        self.assertRegex(self.reply, r"`PASS` with no findings is a valid close", "a clean review can close")
        self.assertIn("scope examined", self.reply, "a clean close names its scope")
        self.assertIn("private temporary directory", self.text)
        self.assertIn("If writes are forbidden", self.text)
        self.assertIn("Honor explicit model choices and runtime restrictions", self.text)
        self.assertIn("missing required independent review belong in Pending", self.text)
        declaration = self.line_with(self.text, "Principles (the kitchen's PRINCIPLES.md):")
        for pid in ("truthful-state", "owner-attention"):
            with self.subTest(declares=pid):
                self.assertIn(f"`{pid}`", declaration, "Pending never turns green; the owner sees only what is material")

    def test_round_budget_and_ui_mode_survive(self):
        self.assertRegex(self.adjudication, r"\*\*Two-round budget per PR:\*\*.*Round 2 reruns \*\*only\*\* round 1's confirmed P0/P1")
        self.assertRegex(self.adjudication, r"UI review budget.*1 round.*design proposal.*2 rounds.*PR")
        self.assertIn("`[[ui_reviewer]]`", self.text)
        self.assertIn("In UI mode, append this block to the prompt", self.text)


if __name__ == "__main__":
    unittest.main()
