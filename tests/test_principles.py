"""Every control names the principle it enforces, and every name is a principle in PRINCIPLES.md."""
import os
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NOT_CONTROLS = {
    "automation/bin/install-schedule": "writes launchd and systemd units; nightly-guard is the control",
    "lib/kitchen/__init__.py": "package marker",
    "lib/kitchen/common.py": "paths and git helpers",
    "lib/kitchen/environment.py": "tool and schedule probes that doctor prints",
}
CANDIDATES = [
    REPO / "bin" / "kitchen",
    *REPO.glob(".github/workflows/*.yml"),
    *REPO.glob("hooks/*"),
    *REPO.glob("skills/*/SKILL.md"),
    REPO / "skills" / "chef-mode" / "playbooks" / "arena.md",
    *REPO.glob("automation/bin/*"),
    *REPO.glob("lib/kitchen/*.py"),
]
CONTROLS = sorted(p for p in CANDIDATES if p.is_file() and p.name != "README.md" and str(p.relative_to(REPO)) not in NOT_CONTROLS)
HEADING = re.compile(r"^## \d+\. .+? \(`([a-z-]+)`\)\s*$", re.MULTILINE)
DECLARATION = re.compile(r"Principles(?: \([^)]*\))?:\s*(.+)")
NAME = re.compile(r"`([a-z][a-z-]*)`")

CHEF_MODE = REPO / "skills" / "chef-mode" / "SKILL.md"
OWNER_TYPED = {
    "wait-what": "the owner types it when a reply did not land; no request routes to it",
    "sharpen": "the owner types it on a prompt of their own; no request routes to it",
}
# The catalog: 13 group heads, each with the principles it groups (pstack's 24 by their own names), in chef-mode's order.
CATALOG = {
    "prove": ["prove-it-works", "test-behavior-not-implementation", "sequence-verifiable-units"],
    "truthful-state": ["explain-the-number"],
    "no-fallbacks": ["outcome-oriented-execution", "migrate-callers-then-delete-legacy-apis"],
    "root-cause": ["fix-root-causes", "attack-the-premise"],
    "encode-lessons": ["encode-lessons-in-structure", "build-the-lever"],
    "owner-attention": ["never-block-on-the-human"],
    "doors": ["exhaust-the-design-space"],
    "evidence": [],
    "small-owned": ["laziness-protocol", "subtract-before-you-add", "minimize-reader-load", "guard-the-context-window"],
    "isolate": ["separate-before-serializing-shared-state", "make-operations-idempotent"],
    "cross-review": [],
    "handoff": [],
    "design": ["foundational-thinking", "redesign-from-first-principles", "model-the-domain", "boundary-discipline",
               "type-system-discipline", "experience-first"],
}
ORDER = [pid for head, members in CATALOG.items() for pid in (head, *members)]
GROUP_OF = {pid: head for head, members in CATALOG.items() for pid in (head, *members)}
FIELDS = ("When", "Action", "Why", "Enforced by")
INDEX_ENTRY = re.compile(r"^( *)- `([a-z-]+)` (.+)$", re.MULTILINE)
RELATIVE_LINK = re.compile(r"\]\((?!https?:)([^)#\s]+)")
CHEF_MODE_MAX_LINES, CHEF_MODE_MAX_BYTES = 75, 7_000
SECTION_MAX_LINES = 25
BRIEF_MAX_LINES = 8


def declared(path: Path) -> list[str]:
    match = DECLARATION.search(path.read_text(encoding="utf-8"))
    return NAME.findall(match.group(1)) if match else []


def enforced_by_a_control(controls) -> set[str]:
    """chef-mode names the 13 group heads to switch them on; it enforces none, so it cannot vouch for one."""
    return {n for path in controls if path != CHEF_MODE for n in declared(path)}


def principle_sections() -> dict[str, str]:
    text = (REPO / "PRINCIPLES.md").read_text(encoding="utf-8")
    return dict(zip(HEADING.findall(text), re.split(r"^## \d+\. ", text, flags=re.MULTILINE)[1:]))


def chef_mode_section(heading: str) -> str:
    text = CHEF_MODE.read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return match.group(1) if match else ""


def field(section: str, name: str) -> list[str]:
    return re.findall(rf"^- \*\*{re.escape(name)}:\*\* (\S.*)$", section, re.MULTILINE)


def worker_brief() -> str:
    match = re.search(r"^ *```\n(.*?)^ *```", chef_mode_section("Working and delegation"), re.MULTILINE | re.DOTALL)
    return match.group(1) if match else ""


class Principles(unittest.TestCase):
    def setUp(self):
        self.ids = HEADING.findall((REPO / "PRINCIPLES.md").read_text(encoding="utf-8"))

    def test_principles_parse_with_unique_ids_in_catalog_order(self):
        self.assertEqual(len(ORDER), 37, "13 group heads plus pstack's 24")
        self.assertEqual(len(set(ORDER)), len(ORDER))
        self.assertEqual(self.ids, ORDER, "PRINCIPLES.md has one `## N. Title (`id`)` section per id, each head before its group")

    def test_each_lookup_key_selects_only_its_heading(self):
        text = (REPO / "PRINCIPLES.md").read_text(encoding="utf-8")
        for pid in ORDER:
            with self.subTest(principle=pid):
                self.assertEqual(text.count(f"(`{pid}`)"), 1, "reserve the lookup key for the heading")

    def test_every_section_stands_alone(self):
        for pid, section in principle_sections().items():
            with self.subTest(principle=pid):
                for name in FIELDS:
                    self.assertEqual(len(field(section, name)), 1, f"exactly one `- **{name}:**` line")
                self.assertNotRegex(section, r"\*\*(?:Parent|Includes)\b", "a section carries its own detail, not a pointer to a parent or leaves")
                self.assertNotIn("](principles/", section, "no per-principle leaf files")
                self.assertLessEqual(section.rstrip("\n").count("\n") + 1, SECTION_MAX_LINES, "a section stays short enough to read at the moment of use")
                self.assertEqual([t for t in RELATIVE_LINK.findall(section) if not (REPO / t).exists()], [])

    def test_every_control_names_known_principles(self):
        for path in CONTROLS:
            with self.subTest(control=str(path.relative_to(REPO))):
                names = declared(path)
                self.assertTrue(names, "no `Principles:` line naming at least one principle")
                self.assertEqual([n for n in names if n not in self.ids], [], "names a principle PRINCIPLES.md does not define")

    def test_every_excused_helper_still_exists(self):
        self.assertEqual([p for p in NOT_CONTROLS if not (REPO / p).is_file()], [], "drop a gone helper from NOT_CONTROLS")

    def test_reviewer_effort_lives_only_in_models_toml(self):
        level = re.compile(r"\b(low|medium|high|xhigh|max)\s+(reasoning\s+)?effort\b", re.IGNORECASE)
        for rel in ("PRINCIPLES.md", "skills/chef-mode/SKILL.md", "skills/second-opinion/SKILL.md", "skills/ui-proposal/SKILL.md",
                    "skills/chef-mode/playbooks/arena.md", "skills/chef-mode/playbooks/init.md"):
            with self.subTest(file=rel):
                text = (REPO / rel).read_text(encoding="utf-8")
                self.assertEqual([m.group(0) for m in level.finditer(text)], [], "set effort in models.toml instead")

    def test_second_opinion_routes_three_vendors_and_checks_model_vendor(self):
        text = (REPO / "skills" / "second-opinion" / "SKILL.md").read_text(encoding="utf-8")
        for token in ("`claude`", "`codex`", "`gemini`", "`claudeAgent`", "`antigravity`", "`reasoningEffort`", "`thought_level`"):
            with self.subTest(token=token):
                self.assertIn(token, text, "second-opinion must document all three vendors, T3 providers, and effort options")
        self.assertRegex(text, r"model's vendor.*not the provider", "self-review check must compare model vendor, not provider alone")
        for pair in ("`effort` for `claudeAgent`", "`reasoningEffort` for `codex`", "`thought_level` for `antigravity`"):
            with self.subTest(pair=pair):
                self.assertIn(pair, text, "each T3 provider maps effort to its own option")
        self.assertIn("`target.model`", text, "T3 reviewers must pin the configured model, not leave the choice to T3")

    def test_second_opinion_defines_ui_mode_and_surface_gate(self):
        text = (REPO / "skills" / "second-opinion" / "SKILL.md").read_text(encoding="utf-8")
        self.assertRegex(text, r"\*\*UI\*\* \(", "UI is a review mode next to Diff and Design")
        self.assertIn("`manifest.json`", text, "UI mode pins captures through a manifest")
        self.assertRegex(text, r"`\[\[ui_reviewer\]\]`.*model vendor", "UI reviewers are filtered by model vendor")
        self.assertRegex(text, r"`\[\[ui_reviewer\]\]`.*not a failure while another cross-vendor entry survives", "filtering a mixed UI panel must not falsely trigger session fallback")
        self.assertRegex(text, r"`\[\[ui_reviewer\]\]`.*reachable.*`\[\[reviewer\.<vendor>\]\]`", "missing or unreachable UI reviewers fall back aloud to the vendor panel")
        self.assertRegex(text, r"`\*-preview\.html`.*`BLOCKED`, never `PASS`", "a preview harness cannot prove parity")
        self.assertRegex(text, r"served-instance.*`head`.*`BLOCKED`", "unproven served-instance SHA must leave parity BLOCKED")
        self.assertRegex(text, r"On a design proposal.*no implementation parity claim", "proposal pre-critique must not be blocked by the PR real-app gate")
        self.assertRegex(text, r"UI review budget.*1 round.*design proposal.*2 rounds.*PR", "UI review has its own round budget")
        reply = text.split("## Reply", 1)[1]
        self.assertRegex(reply, r"`BLOCKED` UI parity gate keeps the Verdict `BLOCKED` and blocks merge even when `Act on` is empty", "lead reply must preserve BLOCKED and block merge even when Act on is empty")

    def test_ui_proposal_contract_and_freeze_gate(self):
        path = REPO / "skills" / "ui-proposal" / "SKILL.md"
        self.assertTrue(path.is_file(), "the ui-proposal skill exists")
        text = path.read_text(encoding="utf-8")
        self.assertIn("disable-model-invocation: true", text, "ui-proposal is manual-only")
        self.assertRegex(text, r"`DESIGN\.md`.*(?:missing|absent).*(?:derive|write)", "proposals anchor to DESIGN.md, written from the repo when missing")
        self.assertRegex(text, r"inventory.*routes.*controls.*feature flags", "the current area's routes, controls and flags are inventoried")
        self.assertRegex(text, r"\*\*1 proposal\*\*.*incremental.*one-way door.*2 structurally distinct", "incremental changes take 1 proposal unless they remove behavior (one-way door)")
        self.assertRegex(text, r"\*\*2 structurally distinct variants\*\*.*never 3", "a new screen gets at most two structural variants")
        self.assertIn("docs/design/<area>/proposal.html", text, "the prototype is a local file in the repo, not an external URL")
        self.assertRegex(text, r"\?v=a\|b&state=", "every reviewable variant and state is URL-addressable")
        self.assertIn('data-ann="<id>"', text, "commentable regions carry data-ann ids")
        self.assertIn('<meta name="ann-rev"', text, "the proposal carries a revision stamp")
        self.assertIn('<script src="./annotate.js" defer></script>', text, "the proposal loads the kitchen's annotate.js")
        self.assertTrue((path.parent / "annotate.js").is_file(), "annotate.js ships next to SKILL.md")
        self.assertIn("docs/design/<area>/notes/round-<n>.json", text, "exported notes land in the repo per round")
        self.assertRegex(text, r"--force-device-scale-factor=2.*#ann=<base64url>&focus=<id>", "one annotated PNG per note through #ann= playback")
        self.assertRegex(text, r"never records audio and writes nothing outside the browser", "no voice capture and no writing server")
        self.assertIn("captures/r<n>/manifest.json", text, "proposal pre-critique writes a capture manifest")
        self.assertRegex(text, r"\*\*1 round\*\* of `second-opinion` in \*\*UI\*\* mode", "one UI pre-critique round before the owner sees it")
        self.assertRegex(text, r"stale.*`ann-rev`", "notes against a stale revision are rejected aloud")
        self.assertRegex(text, r"\*\*resolution table\*\*.*`done`.*`rejected`.*`question`", "every note ID closes in a resolution table")
        self.assertIn("Freeze `docs/design/<area>/approved/`", text, "the approved baseline is frozen in the repo")
        self.assertRegex(text, r"inlined or snapshotted inside `approved/`", "frozen HTML snapshots its rendering dependencies")
        self.assertRegex(text, r"\*\*first commit\*\* on the implementation branch, before any production code", "the freeze lands before any production code")
        self.assertIn("git diff --quiet <freeze-sha> <head> -- docs/design/<area>/approved/", text, "implementation PRs check approved/ against pinned head")
        self.assertIn("--bind 127.0.0.1", text, "the review server binds loopback only")
        self.assertEqual(text.count("0.0.0.0"), text.count("Never bind `0.0.0.0`"), "0.0.0.0 appears only as a prohibition")
        self.assertNotIn("—", text, "no em dashes")

    def test_arena_playbook_and_init_ui_bridge(self):
        arena = REPO / "skills" / "chef-mode" / "playbooks" / "arena.md"
        self.assertTrue(arena.is_file(), "the arena playbook exists")
        self.assertIn(arena, CONTROLS, "arena is tracked in CONTROLS")
        text = arena.read_text(encoding="utf-8")
        self.assertLessEqual(text.count("\n"), 75, "arena stays a short playbook")
        self.assertNotIn("—", text, "no em dashes")
        self.assertEqual(set(declared(arena)), {"prove", "truthful-state", "doors", "evidence", "isolate"},
                         "arena declares the exact principles it enforces")
        playbooks = CHEF_MODE.read_text(encoding="utf-8").split("## Playbooks", 1)[1].split("\n## ", 1)[0]
        self.assertIn("(playbooks/arena.md)", playbooks, "chef-mode routes to the arena playbook")
        self.assertRegex(text, r"(?si)all 3.*one-way door.*measurable experiment.*at least 2 structurally distinct", "a 3-condition entry gate")
        self.assertRegex(text, r"(?si)one-way door.*two structurally distinct options.*approval", "one-way door still requires two distinct options for owner approval")
        self.assertRegex(text, r"(?s)`explain-the-number`.*hypothesis.*dataset snapshot.*metrics.*noise floor.*stop rules", "pre-registration before coding")
        self.assertRegex(text, r"(?s)fails? red.*N\+1.*cross-tenant", "the shared harness fails red on planted N+1 and cross-tenant defects")
        self.assertIn("~/.cache/kitchen-arena/<run-id>/", text, "candidate worktrees use a unique run-id under ~/.cache")
        self.assertRegex(text, r"never `/tmp`", "never /tmp")
        self.assertRegex(text, r"(?s)strictly sequential.*`2x`.*noise floor.*tie", "sequential runs and a 2x noise floor tie rule")
        self.assertRegex(text, r"`unknown` or `incomplete`", "failed runs are unknown or incomplete")
        self.assertRegex(text, r"(?s)leading candidates sit within `2x` the noise floor of each other.*end without a measured winner.*tie or `incomplete`",
                         "ties against baseline or among leaders and incomplete runs can end without a winner")
        self.assertRegex(text, r"(?s)\*\*1 base winner\*\*.*at most \*\*1 surgical graft\*\*.*re-run the full harness", "1 base plus at most 1 re-measured graft")
        self.assertRegex(text, r"(?s)must exit 0.*no match.*git worktree list.*docker ps -a --filter label=arena=<run-id>.*docker volume ls --filter label=arena=<run-id>",
                         "cleanup proof requires exit 0 and empty run-id-scoped listings")
        self.assertIn("`decisions.md`", text, "the outcome and losers' reasons are handed off")
        init = (REPO / "skills" / "chef-mode" / "playbooks" / "init.md").read_text(encoding="utf-8")
        self.assertNotIn("—", init, "no em dashes")
        self.assertRegex(init, r"\*\*UI guardrails\*\* \(optional\)", "init offers UI guardrails as an option")
        for token in ("`DESIGN.md`", "44px", "overflow", "git diff --quiet <freeze-sha> <head> -- docs/design/<area>/approved/", "`$V shots`"):
            with self.subTest(init_token=token):
                self.assertIn(token, init, "init's UI guardrails name each piece")
        prove = init.split("## 4. Prove it", 1)[1].split("\n## ", 1)[0]
        self.assertRegex(prove, r"UI guardrails.*`\$V shots.*`manifest.json`.*served-instance.*`HEAD`.*fail red on a planted defect.*committed change to `approved/`",
                         "init proves the UI guardrails including committed approved/ drift")
        verify = REPO / "skills" / "chef-mode" / "playbooks" / "init" / "verify"
        for name in ("README.md", "SKILL.md.tmpl"):
            with self.subTest(verify=name):
                body = (verify / name).read_text(encoding="utf-8")
                self.assertRegex(body, r"`(?:\$V )?shots(?: <feature>)?` \(optional\)", "shots is an optional command")
                self.assertRegex(body, r"real running app.*`HEAD`.*never.*`\*-preview\.html`", "shots captures the real app at HEAD")
                self.assertRegex(body, r"`manifest.json`.*recording.*`file`.*`url`.*`sha`.*`viewport`.*`state`.*`rows`.*served-instance verification",
                                 "shots records every manifest field plus served-instance verification")

    def test_chef_mode_index_shows_every_id_and_action_in_13_groups(self):
        self.assertEqual(sorted(declared(CHEF_MODE)), sorted(CATALOG), "chef-mode switches on the 13 group heads")
        self.assertEqual(enforced_by_a_control([CHEF_MODE]), set())
        decisions = chef_mode_section("Decisions")
        self.assertIn("[actions](actions.md)", decisions)
        catalog_intro = (CHEF_MODE.parent / "PRINCIPLES.md").read_text(encoding="utf-8").split("## 1.", 1)[0]
        for link in RELATIVE_LINK.findall(catalog_intro):
            for folder in (CHEF_MODE.parent, REPO):
                self.assertTrue((folder / link).is_file(), f"broken catalog link from {folder}: {link}")
        self.assertIn("[PRINCIPLES.md](PRINCIPLES.md)", decisions)
        self.assertFalse(INDEX_ENTRY.findall(CHEF_MODE.read_text(encoding="utf-8")))
        section = (CHEF_MODE.parent / "actions.md").read_text(encoding="utf-8")
        self.assertIn("[PRINCIPLES.md](PRINCIPLES.md)", section, "the index points at the one reference")
        self.assertNotIn("](principles/", section, "no per-principle leaf files")
        entries = INDEX_ENTRY.findall(section)
        self.assertEqual([pid for _, pid, _ in entries], ORDER, "every id once, in catalog order")
        self.assertEqual([pid for indent, pid, _ in entries if not indent], list(CATALOG), "the 13 heads are top-level entries")
        head = None
        sections = principle_sections()
        for indent, pid, action in entries:
            with self.subTest(principle=pid):
                head = head if indent else pid
                self.assertEqual(GROUP_OF[pid], head, "a nested entry sits under its own group head")
                self.assertIn(pid, sections, "the index must resolve to a standalone principle")
                self.assertEqual(field(sections[pid], "Action"), [action], "the visible action is the section's Action")

    def test_chef_mode_uses_the_decision_at_the_point_of_change(self):
        choices = chef_mode_section("Decisions")
        for question in ("What changes for the user?", "Who owns the decision?",
                         "What would disprove the fix?", "What needs to survive?"):
            with self.subTest(question):
                self.assertIn(question, choices)
        self.assertIn("one owner", choices)
        self.assertIn("same example through each consumer", choices)
        self.assertIn("independent enforcement at trust boundaries", choices)
        self.assertIn("Show the test failing without the fix", choices)

    def test_resume_separates_owner_corrections_from_inference(self):
        continuity = chef_mode_section("Continuity")
        self.assertIn("existing task handoff", continuity)
        self.assertIn("latest correction distinct from your inference", continuity)
        self.assertIn("latest applicable owner correction wins", continuity)
        self.assertIn("never permission", continuity)
        self.assertIn("create a task-local handoff", continuity)
        self.assertIn("approval sources", continuity)
        self.assertIn("outside the workspace", continuity)
        self.assertIn("If writes are forbidden, keep it in the session", continuity)
        self.assertIn("active guide path", continuity)
        self.assertIn("goal and the next step", continuity)
        self.assertIn("latest correction", worker_brief())

    def test_chef_mode_routes_every_skill_and_stays_short(self):
        text = CHEF_MODE.read_text(encoding="utf-8")
        self.assertLessEqual(text.count("\n"), CHEF_MODE_MAX_LINES)
        self.assertLessEqual(len(text.encode("utf-8")), CHEF_MODE_MAX_BYTES)
        section = text.split("## Playbooks", 1)[1].split("\n## ", 1)[0]
        routed = {name for row in section.splitlines() if row.startswith("|")
                  for name in NAME.findall(row.rstrip(" |").rsplit("|", 1)[-1])}
        skills = {p.parent.name for p in REPO.glob("skills/*/SKILL.md")} - {"chef-mode"}
        self.assertEqual(len(skills), 14, "all 15 skills stay")
        self.assertEqual(sorted(skills - routed - set(OWNER_TYPED)), [], "add a row to chef-mode's playbook table")
        self.assertEqual(sorted(set(OWNER_TYPED) - skills), [], "drop a gone skill from OWNER_TYPED")

    def test_chef_mode_links_the_single_reference(self):
        self.assertTrue((REPO / "skills" / "chef-mode" / "PRINCIPLES.md").is_symlink())
        self.assertEqual((REPO / "skills" / "chef-mode" / "PRINCIPLES.md").resolve(), (REPO / "PRINCIPLES.md").resolve())
        self.assertFalse(os.path.lexists(REPO / "skills" / "chef-mode" / "principles"), "the leaf symlink is gone")
        self.assertFalse(os.path.lexists(REPO / "principles"), "the leaves live in PRINCIPLES.md sections")

    def test_worker_brief_is_short_and_pastes_no_principles(self):
        brief = worker_brief()
        self.assertTrue(brief, "chef-mode carries a fenced worker brief")
        self.assertLessEqual(brief.count("\n"), BRIEF_MAX_LINES)
        self.assertNotIn("Principles", brief, "the brief carries the action that applies, not the list")
        self.assertEqual([pid for pid in ORDER if f"`{pid}`" in brief], [], "no principle ids pasted into the brief")
        for label, pattern in (
            ("goal and limits", r"(?m)^ *Goal: .*\| Out of scope: "),
            ("exact revision and scope", r"(?m)^ *Base SHA: .*Worktree.*Owns"),
            ("literal project rule and its source", r"(?m)^ *Project rule: .*literal.*source"),
            ("authority, stopping BLOCKED", r"(?m)^ *Authority: .*BLOCKED on one-way doors, missing approval or missing access"),
            ("optional risk", r"(?m)^ *Risk: .*only when known"),
            ("verify is the whole bar", r"(?m)^ *Verify: .*expected outcome.*add no extra gates"),
            ("report with evidence and gaps", r"(?m)^ *Report: PASS / ISSUES / BLOCKED.*SHA.*measured or inferred evidence.*gaps"),
        ):
            with self.subTest(line=label):
                self.assertRegex(brief, pattern)
        working = chef_mode_section("Working and delegation")
        self.assertRegex(working, r"(?i)omit an empty `Risk`", "the risk line is optional")
        self.assertRegex(working, r"(?i)write the action that applies", "the brief builds the relevant action into its lines")

    def test_chef_mode_keeps_authority_review_budget_and_caps(self):
        text = CHEF_MODE.read_text(encoding="utf-8")
        self.assertIn("disable-model-invocation: true", text, "chef-mode stays manual-only")
        doors = chef_mode_section("Doors and autonomy ladder")
        for label, pattern in (
            ("rung from the shared base", r"`git show origin/<base>:AGENTS\.md`\), never from the branch under review"),
            ("absent rung", r"(?i)absent = `propose`"),
            ("unreadable rung", r"(?i)unreadable = unknown.*do not merge"),
            ("outside chef mode", r"Outside chef mode, leave merges to the owner"),
            ("merge gate", r"`merge`: .*green on the PR head.*verify method passed.*`second-opinion` at `PASS`.*no confirmed P0/P1.*`Pending`"),
            ("changed head", r"new head needs fresh checks"),
            ("one-way doors", r"One-way doors and owner-only merges wait for the owner on every rung"),
            ("concrete boundaries", r"migrations, data deletion, removal of relied-on behavior, auth, tenant scope, shared history rewrites, installers, published contracts or other one-way actions.*two options.*explicit approval"),
            ("never unasked", r"Never deploy to production, publish, or message people without explicit request"),
            ("broad search", r"round 1 searches broadly"),
            ("lead admission", r"admit a finding.*material harm.*confirmed P0/P1"),
            ("round 2", r"(?i)round 2 reruns only those repros"),
            ("gaps", r"(?i)missing mandatory evidence.*gap.*never upgrade ISSUES, BLOCKED"),
        ):
            with self.subTest(doors=label):
                self.assertRegex(doors, pattern)
        working = chef_mode_section("Working and delegation")
        for label, pattern in (
            ("parallel cap", r"at most 5 subagents in parallel"),
            ("isolated writers", r"Every editing worker gets its own worktree"),
            ("models", r"`~/\.config/kitchen/models\.toml`.*session model and say so aloud"),
            ("independence", r"cannot satisfy required independent review"),
            ("no polling", r"\*\*No polling:\*\*"),
            ("batch merge", r"merge branches one at a time"),
        ):
            with self.subTest(working=label):
                self.assertRegex(working, pattern)
        review = principle_sections()["cross-review"]
        for pattern in (r"Two rounds per PR", r"material harm", r"audit ledger", r"Never upgrade ISSUES, BLOCKED or missing evidence to PASS"):
            with self.subTest(cross_review=pattern):
                self.assertRegex(review, pattern)

    def test_every_principle_is_enforced_or_says_rule_only(self):
        """`rule only` exactly when no control names the id; a grouped principle cites only controls of its group."""
        sections = principle_sections()
        cited = enforced_by_a_control(CONTROLS)
        declares = {name: set(declared(path)) for path in CONTROLS
                    for name in (path.parent.name if path.name == "SKILL.md" else path.name,)}
        for pid in self.ids:
            with self.subTest(principle=pid):
                enforced = field(sections[pid], "Enforced by")
                self.assertTrue(enforced, "no `Enforced by:` line")
                rule_only = enforced[0].startswith("rule only")
                self.assertNotEqual(pid in cited, rule_only, "say `rule only` when, and only when, no control names this id")
                if pid not in CATALOG:
                    named = [n for n in NAME.findall(enforced[0]) if n in declares]
                    self.assertEqual([n for n in named if not declares[n] & {pid, GROUP_OF[pid]}], [],
                                     "a named control must name this principle or its group head")


if __name__ == "__main__":
    unittest.main()
