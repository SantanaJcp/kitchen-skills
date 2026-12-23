"""second-opinion's attempt records: the ledger example is valid JSON Lines and compares reviewers without inventing or double-counting."""
import copy
import json
import re
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "second-opinion" / "SKILL.md"
KEYS = {"attempt", "round", "scope", "author_model", "requested_model", "reviewer_model", "elapsed_s", "outcome", "gaps",
        "candidates", "recheck"}
LISTS = {"act_on", "pending", "decide", "noted", "dismissed"}


def distinct(records: list[dict], name: str) -> set[str]:
    return {cid for r in records for cid in (r["candidates"] or {}).get(name, [])}


def defects(records: list[dict]) -> list[str]:
    """What breaks the documented contract in one ledger's records."""
    found, placed = [], {}
    confirmed = distinct([r for r in records if r["round"] == 1], "act_on")
    if len({r["attempt"] for r in records}) != len(records):
        found.append("attempt reused")
    for r in records:
        if type(r["round"]) is not int or r["round"] not in (1, 2):
            found.append("round")
        if set(r) != KEYS:
            found.append("keys")
        elapsed = r["elapsed_s"]
        if elapsed is not None and (type(elapsed) not in (int, float) or elapsed < 0):
            found.append("elapsed")
        gaps_fit = {"completed": r["gaps"] == [], "partial": r["gaps"] != [], "failed": r["gaps"] is None}
        if not gaps_fit.get(r["outcome"], False):
            found.append("outcome and gaps")
        if (r["candidates"] is None) != (r["outcome"] == "failed"):
            found.append("candidates unknown only when failed")
        lists = r["candidates"] or {}
        if r["candidates"] is not None and set(lists) != LISTS:
            found.append("lists")
        ids = [cid for members in lists.values() for cid in members]
        if len(ids) != len(set(ids)):
            found.append("ID repeated in one run")
        for name, members in lists.items():
            if any(placed.setdefault(cid, name) != name for cid in members):
                found.append("shared ID with two dispositions")
        if r["recheck"] and (r["round"] == 1 or not set(r["recheck"]) <= confirmed):
            found.append("recheck without a confirmed original")
        if not set(r["recheck"].values()) <= {"fixed", "not_fixed", "unknown"}:
            found.append("recheck result")
        if r["outcome"] == "failed" and set(r["recheck"].values()) - {"unknown"}:
            found.append("failed run claims a recheck")
        if set(r["recheck"]) & set(ids):
            found.append("rechecked ID raised again")
    return found


class ReviewMeasurement(unittest.TestCase):
    def setUp(self):
        workflow = SKILL.read_text(encoding="utf-8")
        self.assertIn("Before dispatch, note the time", workflow)
        self.assertIn("[one private record per review attempt](attempts.md)", workflow)
        self.section = SKILL.with_name("attempts.md").read_text(encoding="utf-8")
        blocks = re.findall(r"```jsonl\n(.*?)```", self.section, re.DOTALL)
        self.assertEqual(len(blocks), 1, "one block, so a reader extracts the records without guessing")
        self.records = [json.loads(line) for line in blocks[0].splitlines()]

    def test_example_ledger_follows_its_own_contract(self):
        self.assertEqual(defects(self.records), [])
        self.assertEqual([r["outcome"] for r in self.records], ["completed", "partial", "failed", "completed"])
        definitions = self.section.split("```")[2]
        for key in sorted(KEYS):
            with self.subTest(key=key):
                self.assertIn(f"`{key}`", definitions, "the prose defines the key")

    def test_shared_candidate_counts_once_per_ledger(self):
        raised = [cid for r in self.records for ids in (r["candidates"] or {}).values() for cid in ids]
        self.assertEqual((len(raised), len(set(raised))), (5, 4), "the example holds a real duplicate")
        self.assertEqual({name: len(distinct(self.records, name)) for name in LISTS},
                         {"act_on": 1, "pending": 1, "decide": 0, "noted": 1, "dismissed": 1})
        self.assertRegex(self.section, r"Count distinct IDs per ledger, not the sum over runs")

    def test_unknown_never_reads_as_zero(self):
        _, partial, failed, recheck = self.records
        self.assertIsNone(partial["elapsed_s"], "an unmeasured time stays unknown")
        self.assertIsNone(failed["candidates"], "a failed run is not a clean one")
        self.assertIsNone(failed["reviewer_model"], "a run that never started has no executed model")
        self.assertTrue(failed["requested_model"], "the failure is still attributable")
        self.assertEqual({name: [] for name in LISTS}, recheck["candidates"], "a finished run with no findings is explicit")
        self.assertRegex(self.section, r"`null` means unknown, never zero")
        self.assertRegex(self.section, r"no findings in the examined scope.*never recall")

    def test_recheck_links_to_the_original_on_the_new_head(self):
        first, last = self.records[0], self.records[-1]
        self.assertEqual(last["recheck"], {"C1": "fixed"})
        self.assertIn("C1", first["candidates"]["act_on"])
        self.assertNotEqual(first["scope"]["head"], last["scope"]["head"], "a fix is rechecked on its own revision")
        self.assertRegex(self.section, r"no result is unverified, not fixed")

    def test_retries_keep_reports_and_rechecks_together(self):
        workflow = SKILL.read_text(encoding="utf-8")
        self.assertIn("reuse the verified original ledger", workflow)
        self.assertIn("Keep the path in the handoff", workflow)
        self.assertIn("including retries and fallback, assign a fresh ID", workflow)
        cli = next(line for line in workflow.splitlines() if line.startswith("- **CLI**"))
        for command in ("codex exec", "claude -p"):
            target = cli.split(command)[1].split("`", 1)[0]
            self.assertIn('"$DIR/review-$attempt.md"', target)

    def test_records_stay_private(self):
        self.assertRegex(self.section, r"never in the owner reply, a repo, a PR or anything published")

    def test_misleading_records_are_rejected(self):
        empty = {name: [] for name in LISTS}
        for label, index, change, expected in (
            ("third round", 3, {"round": 3}, "round"),
            ("unreported buckets", 0, {"candidates": {}}, "lists"),
            ("failure shown as clean", 2, {"candidates": empty}, "candidates unknown only when failed"),
            ("completed with gaps", 0, {"gaps": ["tests not read"]}, "outcome and gaps"),
            ("partial without gaps", 1, {"gaps": []}, "outcome and gaps"),
            ("estimated time", 0, {"elapsed_s": "~7 min"}, "elapsed"),
            ("duplicate in one run", 0, {"candidates": {**empty, "act_on": ["C1", "C1"]}}, "ID repeated in one run"),
            ("split disposition", 1, {"candidates": {**empty, "dismissed": ["C1"]}}, "shared ID with two dispositions"),
            ("orphan recheck", 3, {"recheck": {"C9": "fixed"}}, "recheck without a confirmed original"),
            ("dismissed recheck", 3, {"recheck": {"C2": "fixed"}}, "recheck without a confirmed original"),
            ("recheck counted again", 3, {"candidates": {**empty, "act_on": ["C1"]}}, "rechecked ID raised again"),
        ):
            with self.subTest(label=label):
                records = copy.deepcopy(self.records)
                records[index].update(change)
                self.assertIn(expected, defects(records))

    def test_unnamed_scope_is_partial_and_failed_recheck_is_unknown(self):
        records = copy.deepcopy(self.records)
        records[1]["gaps"] = None
        records[3].update(outcome="failed", gaps=None, candidates=None, recheck={"C1": "unknown"})
        self.assertEqual(defects(records), [])
        records[3]["recheck"] = {"C1": "fixed"}
        self.assertIn("failed run claims a recheck", defects(records))


if __name__ == "__main__":
    unittest.main()
