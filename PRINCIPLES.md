# Principles

Chef mode starts when the owner asks for it. Project rules and permissions still apply. Installed project hooks can run independently.

Search for the parenthesized ID including backticks. Only headings use that format. Each of the 37 sections stands alone, in the same 13 groups as the Chef Mode index. A control declares IDs on its `Principles:` line. `rule only` means no control declares that ID directly. A related workflow may help, but the decision still depends on the agent.

Sources include Matt Pocock's conversation with poteto about agent workflows (the video), all 24 Pstack principles under their own names, the Kitchen deck and incidents cited by PR.

## 1. Prove it on the real thing (`prove`)

Inspect the app, command output or stored record. Require an independent expected result and a test that fails without the change. A successful build or worker summary alone proves neither.

- **When:** before you claim anything is done, fixed or safe, and before you accept a worker's claim.
- **Action:** Verify the requested outcome through the real interface before claiming success.
- **Why:** a wrong "done" costs more than the check, and a test that cannot fail catches nothing. Verification is what turns a prompt into a loop (the video); agents love tautological tests (the video). The kitchen's own review found controls reporting success they had not earned (PR #22).
- **Enforced by:** `kitchen-guard` (blocks `--no-verify` / `-n` and `core.hooksPath` overrides); the init playbook (every `bin/check` command run and seen to pass, commit tier green twice and red on a planted defect); the nightly guard; the `audit-verification` skill; the `formal-verification` skill (every property goes red on a named mirrored mutation before it counts); the arena playbook (`playbooks/arena.md`: a shared harness red on planted defects before any candidate run counts, and a graft re-measured); the Skeptic lens of `second-opinion`.

## 2. Prove It Works (`prove-it-works`)

- **When:** after a task, before you say it is done, fixed or safe, and whenever a cached artifact, a preview, a long-running process or a delegated result could be stale.
- **Action:** Tie evidence to the real running target and the revision being judged.
- Read the actual value, not a derived or cached copy of it. Check that a process is alive directly, not through state it left behind, and identify the served build independently of the checkout.
- When the check fails, suspect the way you observed before you suspect the system.
- Script the check when you can and keep its output, so a reviewer reruns the same comparison instead of trusting your word.
- Keep the artifact where the owner can see it; commit it only when the trail must be auditable later, such as a large migration.
- **Why:** a summary or a stale build passes for the result until someone looks. The kitchen's own review found controls reporting success they had not earned (PR #22).
- **Enforced by:** rule only; `audit-verification` checks that a project's verify skill still drives the real app and can fail.

## 3. Test Behavior, Not Implementation (`test-behavior-not-implementation`)

A test is a claim about what the code does for its users: a caller, a person, another service. Behavior is what they can observe: return values, errors, state they can read back, a request sent, a row written. Implementation is what they cannot: private helpers, call order, intermediate data.

- **When:** you write, change, keep or delete a test.
- **Action:** Derive expectations independently. Break the behavior and prove the test catches it.
- **Break the behavior:** return a wrong value, skip an effect, do it twice, revert the fix. The test must fail; if it passes, it proves nothing. Usual causes: an assertion looser than the contract, an expected value computed the way the code does, a restated constant no code path reads, an assertion on data the test built itself.
- **Change the internals:** keep every observable result and restructure underneath. The test must pass; if it fails, it is pinned to the implementation and catches no bug.
- Keep the tests that pass both; rewrite or delete the rest. Drive the code through its users' interface with a concrete input, and take the expected value from the requirement, not from a run of the code.
- The contract decides, not the shape of the assertion. A mock assertion counts as behavior only when the contract promises it: "an empty cart never charges" makes "the payment client got no call" behavior, paired with a case where the charge happens. The payload an external service receives is behavior; a call to an internal helper is not. The error type callers branch on is the contract; an exact message no caller reads is not. An invariant (a key present in two tables, a type check) is behavior too.
- **Why:** a test that cannot fail catches nothing, and a test pinned to internals breaks on every refactor without catching a bug. No test beats a tautological one.
- **Enforced by:** rule only.

## 4. Sequence Work into Verifiable Units (`sequence-verifiable-units`)

- **When:** multi-step work (sweeps, migrations, runs of similar edits), and how you stack commits and pull requests.
- **Action:** Verify each small unit before building on it.
- **Execution:** each unit is a bracket: known-good state, one change, run the check, go on. Start from a clean, current base so every check measures against the real baseline. When a script does the edits, the per-unit check is nearly free; run it anyway, then check the combined result.
- **Delivery:** stack commits and pull requests in the order that proves the work: the failing test, then the fix on top; or a subtraction before the reshape, a baseline before the treatment, the scaffold before the feature. Each commit lands on its own, and the sequence reads as an argument a reviewer can replay red, then green.
- **Why:** a break caught at the unit that caused it is cheap to find; one caught after a batch is buried under work built on it.
- **Enforced by:** rule only.

## 5. Unknown is never green (`truthful-state`)

Never invent counts, freshness, progress or success. A read that failed is `unknown`, a skipped check is `skipped`, a run without steps is `incomplete`.

- **When:** every report, every status line, every automation you write.
- **Action:** Keep unknown, skipped, incomplete and failed results distinct from success.
- **Why:** the owner acts on what the screen says. A `0` that means "could not read" hides the exact failure the screen exists to show: an earlier status check turned a failed `git status` into `dirty: 0` (PR #22), and a product dashboard showed `0` instead of "unknown" for failed requests.
- **Enforced by:** the nightly guard (records `incomplete` and is never green without steps); `kitchen retro` (prints its coverage line with unknown/unreachable sources); `second-opinion` (treats a missing review as a gap); the arena playbook (a failed or missing run is `unknown` or `incomplete`, never interpolated); `audit-verification` and `catch-me-up`.

## 6. Explain the Number (`explain-the-number`)

- **When:** before you measure, and before you trust, report or act on a number you measured: a speedup, a regression, a latency, a count, an eval result.
- **Action:** Set the decision threshold before measuring. Check variation and the limiter.
- **Write the decision down before you run:** the result that would change a decision, and the noise floor. Stop when the spread between runs is larger than the effect.
- **Ask "why not double?"** Name what bounds the result (a core, a lock, the disk, the network, the load generator itself) from a profile or counters read during a run, mapped to the source. A guess from reading code is not a limiter.
- **Rule out, with evidence, what else the number could measure:** errors, skipped or cached work, code that never ran, a side left on default settings, mismatched environments, noise, a piece too small to matter end to end.
- **Keep the evidence next to the number:** run count, spread and limiter, in the report or a linked artifact. For an eval, ask the same of the trials: did every run do the task, and does the gap hold across trials and models.
- You skipped this when a run started without the result that would change a decision, when a number has no run count, spread or named limiter, or when the time saved is larger than the time the changed piece took.
- **Why:** a number without spread or limiter may measure errors, cache hits or noise, and the owner acts on it as if it measured the change. When noise dominates, the gain is unproven.
- **Enforced by:** rule only; the arena playbook pre-registers its metrics, noise floor and stop rules before any candidate runs.

## 7. No fallbacks; fail loud (`no-fallbacks`)

Report where a fallback fires and what it hides. Get approval before changing it. The owner's exception (2026-10-29) permits a disclosed session model when the configured worker or reviewer is unset or unreachable. Respect explicit model requests and runtime restrictions. A substitute cannot count as independent review.

- **When:** error handling, defaults, retries, "just in case" branches, model or tool substitutions, compatibility layers.
- **Action:** Surface failures and reject degraded paths. Disclose permitted model substitutions.
- **Why:** a fallback turns a failure into a quiet wrong answer that you find much later, in the wrong place, and the system claims it worked. The owner's own rule, from repeated corrections.
- **Enforced by:** `kitchen-guard` blocks with exit 2 when it cannot read its input or split a guarded command; `kitchen install` and `kitchen guards` refuse files they cannot parse or do not manage; `second-opinion` reports session-model fallback aloud. In project code: rule only.

## 8. Outcome-Oriented Execution (`outcome-oriented-execution`)

- **When:** planned rewrites and migrations with explicit phase boundaries.
- **Action:** Plan migrations around a verified end state and safe rollout boundaries.
- End-state integrity beats transitional stability: breakage in between is fine when it is planned, scoped, reversible and kept away from what is deployed. Say up front where it is acceptable, and keep every deployed contract working through each externally visible phase.
- Keep strong checks on the areas you are touching while you migrate, and run the full static and runtime verification when the plan completes.
- **Why:** compatibility code written to keep every step stable becomes permanent debt. A temporary dual path is a fallback in waiting; converge instead.
- **Enforced by:** rule only.

## 9. Migrate Callers Then Delete Legacy APIs (`migrate-callers-then-delete-legacy-apis`)

For a coordinated internal change, remove the obsolete implementation as you migrate its callers. Preserve contracts that external or offline clients still depend on.

- **When:** you introduce a new API while callers of the old one still exist.
- **Action:** Move internal callers together. Confirm external and offline consumers migrated or retired before removal.
- Update the tests to assert the new contract; delete tests that only protected the old implementation.
- Find every consumer first, including offline clients and other repositories. The single change applies when none of them still depends on the old API and the project can take a coordinated breaking change, as part of a simplification or refactor.
- If the deletion removes behavior someone relies on, or the API is published, treat it as a one-way door. Sketch two options and get the owner's approval first.
- **Why:** a kept old path is a fallback: two behaviors to test, and a quiet route back to the one you meant to remove.
- **Enforced by:** rule only.

## 10. Fix the cause, not the symptom (`root-cause`)

Get a failing reproduction, fix the cause and check other paths for the same fault. Keep guards active.

- **When:** anything broken, failing, flaky or slow whose cause is not known.
- **Action:** Reproduce failures and slowdowns first, then test a falsifiable explanation.
- **Why:** symptom fixes pile up and the bug comes back somewhere else; agents use a comment as an excuse for a patch. The deck's bug flow: red repro, failing test, minimal fix.
- **Enforced by:** the `find-the-cause` and `no-comments` skills. Otherwise rule only.

## 11. Fix Root Causes (`fix-root-causes`)

Trace the observed symptom back to the first wrong decision.

- **When:** debugging anything broken, failing, flaky or slow, above all when the failure shows far from its origin.
- **Action:** Trace the first wrong decision and check other paths sharing it.
- Reproduce first, red. Ask "why" at each step until the answer is a wrong decision in the code, not a consequence of an earlier one. When stuck, instrument: read the actual error and the actual state; do not guess.
- Ask whether the state that triggered the symptom is legitimate. If it is, the code that broke on it is the cause, and a guard there is the fix. If it should never exist, a check where it broke hides the bug: find what produced it. Guards, retries, swallowed errors, clamped values and dropped state are the usual hiding places.
- When it fails only after a restart, suspect persisted state first: config, caches, lock files, serialized state.
- Fix the pattern, not the instance: grep for every place with the same fault. A workaround that needs a paragraph of comment to justify it means the code is wrong.
- After a deep dig, propose the cheap, always-on signal (a log line, a status field, an assertion) that would have shown the cause at first look.
- **Why:** a fix where the symptom surfaced leaves the producer in place, so the bug returns somewhere else.
- **Enforced by:** rule only; `find-the-cause` is the workflow.

## 12. Attack the Premise (`attack-the-premise`)

- **When:** two or more fixes that share one premise have failed the same check.
- **Action:** After two failed fixes, test their common assumption before a third.
- Write the premise down: the one sentence every failed fix assumed.
- Test it before the next fix: make an observation that would come out differently if the premise were false. Look at how the failures are distributed, not only how large they are, and make the check rerunnable.
- Follow the evidence. If it contradicts the premise, look for what the failures share that the premise did not predict. If it confirms the premise, follow `fix-root-causes` to see whether earlier fixes treated a consequence.
- Remove the condition instead of compensating for it: a mechanism that cleans up after the cause leaves it in place and adds work on every run.
- **Why:** a third fix on the same premise spends effort where the evidence says the cause is not.
- **Enforced by:** rule only; `find-the-cause` carries it as a step.

## 13. A repeated correction is an environment defect (`encode-lessons`)

Choose the strongest layer that would have prevented the incident. Automate mechanical checks and reserve prose for judgment.

- **When:** every correction, every review miss, every incident.
- **Action:** Prevent repeats at the strongest layer available, from code to tests, lint, hooks, AGENTS.md, skills or memory.
- **Why:** "If someone always trips in the same place, you fix the floor; you don't ask them to be careful" (poteto, in the deck). Correct the environment, not the one agent (the video). Rules that used to be text are now enforced by `kitchen-guard` (PR #31).
- **Enforced by:** the `retro` skill and `kitchen retro`; `no-comments`; attack corpora in `tests/corpus/` (a miss found in review becomes a bypass case); `kitchen check`; `kitchen-guard`; `tests/test_principles.py`.

## 14. Encode Lessons in Structure (`encode-lessons-in-structure`)

- **When:** you write the same instruction a second time, or a mistake a machine could detect recurs.
- **Action:** Prove the prevention fails on the original mistake and passes on the fix. Retire the reminder.
- If the fix is structural, use only the structural fix: the instruction was the symptom. Keep a local rule in the project it governs.
- If the lesson needs judgment and cannot be encoded, make the instruction more prominent and add an example of the failure it prevents.
- **Why:** prose is read once and drifts; a check fires every time. Three kitchen rules that used to be text are now hooks (PR #31).
- **Enforced by:** rule only; `retro` proposes the layer for each repeated correction.

## 15. Build the Lever (`build-the-lever`)

Build the tool that does or proves the work (a codemod, script, generator, query) instead of doing it by hand. Skip it only for a couple of obvious edits you can see at a glance.

- **When:** any work that is not trivial: edits, migrations, analyses, checks.
- **Action:** Prove a repeatable recipe on one item before automating the rest.
- Do the first unit by hand to learn the recipe, then build the tool; prove it by rerunning it on that unit and diffing. Make it safe to rerun: a second run leaves correct state unchanged.
- A deterministic script beats fanning workers out to hand-apply what it could do in one pass. When you do fan out, give the workers one brief with the recipe, the check and what not to touch.
- Build the smallest script that does the job, never a framework. Commit it when the work outlives the session.
- You skipped this when you cite it and the diff holds no script, codemod, generator or shared brief.
- **Why:** a tool does the work the same way every time, reruns for free, and is one artifact a reviewer can read and rerun: "trust me" becomes "run this".
- **Enforced by:** rule only.

## 16. Spend the owner's attention only on decisions (`owner-attention`)

Run and interpret checks yourself. Report exceptions briefly. Lead with any decision that requires the owner, numbered so they can reply “1 yes, 2 B”.

- **When:** planning, reporting, designing any check or automation.
- **Action:** Act on reversible choices within scope. Number owner decisions and recommend an option.
- **Why:** the owner was the bottleneck: dozens of "how is it going?" and "push it to dev" in one week (the deck), 18 merges approved by hand. "Where am I the bottleneck?" and "sample instead of block" (the video). A control the owner has to read is a cost, not a safeguard: a control must buy autonomy (PR #22).
- **Enforced by:** `second-opinion` keeps minor and dismissed findings in the audit ledger. The nightly guard notifies on red or incomplete runs and maintains a single issue until green. The init playbook asks only what the repo cannot answer. `catch-me-up`, `make-me-realize`, `feature-xray`, `sharpen`, `unslop`, `wait-what` and `ui-proposal` structure requests for owner input.

## 17. Never Block on the Human (`never-block-on-the-human`)

- **When:** you are tempted to ask "should I do X?" about reversible work or an ordinary execution detail.
- **Action:** Continue authorized reversible work while a separate decision waits.
- Proceed, then present: do X and say why, instead of asking whether to. When you notice a problem, record it and fix it in the next round.
- Product direction comes from the owner; execution does not wait for them.
- One-way doors, messages to others and publication require the owner's explicit request on every rung. A question grants no authority.
- **Why:** a wrong call on a two-way door costs less than a blocked agent.
- **Enforced by:** rule only.

## 18. Know your doors (`doors`)

Read `Autonomy:` and exceptions from `git show origin/<base>:AGENTS.md`. An absent rung means `propose`. If the base is unreadable, do not merge. In chef mode, `merge` covers your own reversible PRs after verification and review of the current head, and `ship` adds stacks and named non-production deploys. Owner-only merges stay with the owner. Apply these limits to every tool.

- **When:** before irreversible work, including schema changes, data deletion, auth, tenant scope, published contracts, installers, production deploys, shared history rewrites or removal of relied-on behavior.
- **Action:** Compare two options and get approval before migrations, deletion, auth, tenancy, published contracts or other one-way actions.
- **Why:** quick reversal makes autonomy practical. The video and deck distinguish reversible and one-way PRs. The owner chose the ladder on 2026-10-06. A one-way change needs two structurally different options, approval and specific proof even when implementation is authorized.
- **Enforced by:** `kitchen-guard` (blocks pushes to shared branches, `--no-verify`, recursive `rm` outside temp/scratch dirs, git commands that discard uncommitted work, denylisted private terms published from the kitchen repo, and AI attribution published from a project that forbids it); the rung rules of `chef-mode`; the init playbook prints one-way doors such as rulesets as decisions, never runs them, and the owner merges its pull request; `ui-proposal` (no production UI code before the owner approves a variant, and implementation PRs never edit the frozen `approved/` baseline); the arena playbook (`playbooks/arena.md`) measures candidates for a one-way door head-to-head before the owner approves it; `kitchen check` blocks private data in this public repo; `.github/workflows/check.yml`.

## 19. Exhaust the Design Space (`exhaust-the-design-space`)

Build two or three competing designs and compare them side by side before you commit. Sketches or throwaway prototypes are enough.

- **When:** a one-way door, or a new interaction or architectural decision with no precedent in the codebase.
- **Action:** For an unfamiliar design, compare structurally different options on the same cases.
- The options must differ in shape, so that they would fail in different ways. A second flavor of the first shape does not count.
- It applies to product design too, where the experience depends on feel rather than logic: prototype it and look.
- For a one-way door, the owner picks between the options before anything runs.
- **Why:** the point is to see the options before the choice is expensive.
- **Enforced by:** rule only; the arena playbook measures candidates for a one-way door head-to-head, and `ui-proposal` gives a new screen two structurally distinct variants.

## 20. Say how you know (`evidence`)

- **When:** every report, review finding and handoff.
- **Action:** Label claims measured (command and result), inferred (source location) or guess. Run available checks yourself.
- **Why:** the owner calibrates trust on the label; an inference presented as a measurement is how wrong decisions get made with confidence. The labels compress the deck's evidence ladder: reproduced it in the app, ran it, showed it cannot happen, pointed at the line, said it.
- **Enforced by:** `second-opinion` findings carry measured or inferred evidence and the principle they violate; `catch-me-up`, `feature-xray`, `formal-verification`, `handoff`, `ui-proposal`, and the arena playbook require evidence labels; the init pull request carries each command and its output.

## 21. Small, owned, short enough to read (`small-owned`)

Prefer the smallest change that does the job. Skills are workflows, not manuals: mechanical steps go into scripts, detail into referenced files. Keep the context window for the work: send bulky reading to workers and keep their conclusions. Few dependencies, all pinned.

- **When:** writing a skill, rule or tool; choosing a dependency; deciding what to load.
- **Action:** Choose the smallest owned change. Put mechanical repetition in scripts.
- **Why:** what an agent does not read, it does not follow. Move the deterministic parts into code and leave only judgment in the skill; skills get smaller as models improve (the video). "If a rule is enough, it is not a skill" (the deck). The kitchen replaced a large suite with a few hundred owned lines (PR #21).
- **Enforced by:** `kitchen check` (`SKILL.md` at most 150 lines, one-line descriptions, folder name equals `name`); the Minimalist lens of `second-opinion`; `no-comments`; `unslop`. Standard library only: rule only.

## 22. Laziness Protocol (`laziness-protocol`)

- **When:** refactoring, sizing a diff, or tempted to add a wrapper, an abstraction, a layer or a flag threaded through calls.
- **Action:** Before adding a layer, try removing the need for it.
- **Consolidate decisions:** do not make the same choice in several places; put it behind one source of truth and pass the result on as a simple value.
- **Minimize the diff:** fewer lines beat elegant boilerplate.
- **No speculative structure:** an abstraction, layer or option nobody asked for yet is cost now and maybe never value. Before adding one, name its second real use and the decision it would own.
- **Why:** every layer is read and maintained from then on. The kitchen replaced a large suite with a few hundred owned lines (PR #21).
- **Enforced by:** rule only.

## 23. Subtract Before You Add (`subtract-before-you-add`)

- **When:** sequencing an addition, refactor or rewrite, including new instructions in a prompt or skill.
- **Action:** Remove superseded work before adding its replacement.
- Removal comes before construction; cut before you polish. Name what the change removes (an instruction, a read, a check, a branch) and compare the net cost.
- Design for observed use, not speculative edge cases: no validators, parsers or guards beyond what the spec demands.
- Remove redundant instructions from prompts and skills. A reference or stub with nothing new in it gets deleted, not kept.
- **Why:** each addition costs every later reader; what an agent does not read, it does not follow.
- **Enforced by:** rule only.

## 24. Minimize Reader Load (`minimize-reader-load`)

Maintainability is the work a reader must do. Count two things: the layers between the question and the answer, and the hidden or mutable state the reader must hold. Line counts and "clean architecture" are proxies.

- **When:** reviewing or shaping code that is hard to trace.
- **Action:** Keep a decision and the state that changes it easy to trace.
- Collapse layers that cost more than they save: one-caller wrappers, adapters with no second implementation, pass-through layers that repeat the same methods. Prefer interfaces that hide real decisions over broad ones that hide little.
- Shrink state scope: returns over mutations, locals over fields, fields over module state, module state over globals. Derive instead of syncing.
- Name an invariant once, at the boundary, not in every consumer. Before adding a layer or a piece of state, ask whether it removes at least as much load elsewhere.
- The test: can a new reader answer "where does X come from?" and "what can change X?" in under 30 seconds?
- **Why:** a flat file of fifty globals can be as hard as six layers of adapters, and the reader pays for either on every change; guard both.
- **Enforced by:** rule only.

## 25. Guard the Context Window (`guard-the-context-window`)

- **When:** context is filling up: large outputs, long files, repeated reads, planning a fan-out.
- **Action:** Read the smallest useful slice. Preserve active constraints before context fills.
- Route bulk reading and raw payloads to workers; keep their conclusions, not their dumps.
- Size each phase and cap its scope: a limit on files per phase, a turn budget, the cost of the mechanism counted.
- Read only the part you need, when you need it: a principle's section at the moment of use, not every file up front.
- Before compaction, carry the verified facts, pending checks, approvals and evidence locations forward; a summary alone proves nothing.
- **Why:** what an agent does not read, it does not follow. Over 89 chef sessions, agents read `PRINCIPLES.md` at the start in 80, yet only 9% of the owner's prompts landed while it was still in context (`decisions.md`, 2026-10-29).
- **Enforced by:** rule only; `kitchen check` caps each `SKILL.md` at 150 lines.

## 26. Separate before you share (`isolate`)

Use one writer per checkout. Integrate exact revisions in a disposable place and check that a second run leaves correct state unchanged.

- **When:** delegating, scheduling jobs, writing installers and state files.
- **Action:** Give parallel writers separate worktrees and integrate pinned revisions serially.
- **Why:** instructions are not concurrency control, and a rerun should never become a debugging session. Measured here: `GIT_*` variables leaking from a worktree wrote junk commits and `core.bare=true` into the shared repo (PR #22).
- **Enforced by:** the nightly guard's dedicated clone and project lock (`automation/lib/supervise.py`); `kitchen install` and `kitchen guards` rerun byte-identical, and the guard runs only in the project that carries it; the init playbook works in its own worktree; the arena playbook keeps candidates in worktrees under `~/.cache` and proves its cleanup; tests use a throwaway repo and `HOME` and drop `GIT_*`.

## 27. Separate Before Serializing Shared State (`separate-before-serializing-shared-state`)

- **When:** concurrent actors might write the same file, key, directory, branch, queue or state object.
- **Action:** Give each writer its own state before considering a lock.
- Find the shared mutable state: files two actors both write, branches both push to, APIs both define and consume.
- By default, remove the shared write target: give each actor its own file, key, branch or directory, and merge only where the results are read. Two workers writing their own field into one state file still share it; two state files do not.
- Only when one shared target is a real invariant, serialize access in structure: a lock file, sequential phases, a single writer, compare-and-swap. "We need a lock" is a design smell to check, not the default. Run the conflicting actions concurrently to prove the separation holds.
- **Why:** instructions and conventions are not concurrency control. Measured here: `GIT_*` variables leaking from a worktree wrote junk commits and `core.bare=true` into the shared repo (PR #22).
- **Enforced by:** rule only.

## 28. Make Operations Idempotent (`make-operations-idempotent`)

- **When:** designing commands, installers, lifecycle steps, sync or loops that run amid crashes, restarts, lost replies and retries.
- **Action:** On retry, reconcile actual state and preserve the next distinct operation.
- Derive each step from the current state, not from what the previous run meant to do: read the state, compare it with the goal, apply only the difference. A repeat then finds nothing left to do, while a genuinely new request still runs.
- Anything a run leaves behind (a lock, a temp file, a half-written record, a claimed job) must be recognizable as stale by the next run, by evidence that holds wherever the last run stopped. Write to a temp path and rename into place; compare artifacts by content, not by creation order.
- Ask: what if it runs twice in a row? What if the last run crashed at every possible point, such as after the effect and before the acknowledgement? If any answer is "it depends on what was left behind", add a reconciliation step.
- **Why:** a rerun should never become a debugging session, and a retry that swallows the next distinct request loses work.
- **Enforced by:** rule only; the tests prove that `kitchen install` and `kitchen guards` rerun byte-identical.

## 29. Another model checks the work, on a budget (`cross-review`)

Two rounds per PR at most. Search broadly first. The lead merges duplicates, checks real callers and preconditions and runs the smallest authorized check that can resolve a serious doubt. Require fixes for confirmed material harm. Recheck only those P0/P1 repros. Keep the original severity and the reason for each decision in the audit ledger. Report material issues, owner decisions and unresolved requirements separately. Never upgrade ISSUES, BLOCKED or missing evidence to PASS.

- **When:** before merge and on auth, tenant scope, sync, data or migration changes. Check delegated results against the brief.
- **Action:** Before merge or on risky changes, get another vendor's review. Allow two rounds at most. Recheck only confirmed P0/P1 fixes.
- **Why:** a different vendor can spot blind spots. Open-ended rounds kept finding new blockers instead of converging (PR #22).
- **Enforced by:** `second-opinion` uses `~/.config/kitchen/models.toml` for model, effort and tier. Run one prompt per reviewer with all three lenses. Refuse the author's vendor. Disclose any permitted session-model fallback as `not a cross-model review`. Missing required independent review blocks a pass. UI review uses `[[ui_reviewer]]` first and requires real app captures served at the pinned head for parity. The lead tracks the budget.

## 30. Write it where the next agent will find it (`handoff`)

Give the worker a goal, exclusions, exact SHA, owned files, permissions and literal project constraint with its source. Turn the relevant action into a concrete check. Include a risk only if known. Ask for PASS, ISSUES or BLOCKED with the tested revision, evidence and gaps.

- **When:** delegating, ending a session, taking a decision.
- **Action:** Search `decisions.md` by topic. Record durable choices there. Leave a self-contained brief.
- **Why:** the next agent has no memory of this conversation, and asking a decision already made spends the owner's attention twice. Past transcripts are the process materialized (the video); the `retro` skill mines them.
- **Enforced by:** the init playbook, the `handoff` skill and `chef-mode-after-compact`. The hook installed by `kitchen guards` asks agents to recover the owner's goal, scope each correction, distinguish approvals from suggestions and check the revision behind the evidence. It includes the 13 group heads and points back to `chef-mode/SKILL.md`.

## 31. Make the right thing the easy thing (`design`)

Choose the data model before writing the logic. Validate at the edges so the inside can trust its types.

- **When:** designing features, data, APIs and modules in a project. The project's AGENTS.md and lint config carry the specifics.
- **Action:** Shape the data so invalid choices are difficult to express.
- **Why:** agents take the shortcut the code allows; "how do I make the easy thing the right thing?" and "there's really only one way to do something" (the video). The codebase is the agents' memory: every copy of a bad pattern makes the next one likelier.
- **Enforced by:** the `formal-verification` skill writes a project's riskiest promise as a model of states and steps, cited to the code, and checks it; the `ui-proposal` skill shapes a UI before its code: a `DESIGN.md` anchor, URL-addressable states, and a frozen `approved/` baseline; otherwise rule only. Each project encodes its own in types and lint under `encode-lessons`.

## 32. Foundational Thinking (`foundational-thinking`)

- **When:** before writing logic: choosing core types and data structures, ordering scaffold and features, deciding what concurrent actors share.
- **Action:** Settle costly ownership and data choices before reversible details.
- **Data structures first:** get the shape right before the logic. Define the core types early, trace every read and write path, and pick structures that match the main paths.
- **Scaffold first:** whatever helps every later phase goes first: CI, lint, test infrastructure, shared types. Setup before features, tests before fixes; subtraction comes before scaffolding.
- **Concurrency:** before sharing state, ask "what if another actor changes this at the same time?" If the answer is not "nothing", isolate.
- At code level, deduplicate structure, not every line: three similar statements beat a premature abstraction. Prefer explicit over clever.
- Each increment lands a coherent abstraction or deepens one; do not spread a capability across callers as special cases.
- **Why:** a structural choice gets expensive once features sit on it, while a code-level detail stays cheap to revise.
- **Enforced by:** rule only.

## 33. Redesign from First Principles (`redesign-from-first-principles`)

- **When:** integrating a new requirement into an existing design, above all when its shape fights the new obligation.
- **Action:** With a new requirement, reconsider the whole contract before patching it.
- Read every affected file and understand the current design.
- Ask: "if we wrote this from scratch with this requirement, what would we build?"
- Carry the change through every reference: types, docs, examples, the rationale.
- Rehearse a likely follow-up before committing to the design. For example, if adding one choice requires editing a type, a menu and a calculation, see whether one definition can supply all three. Keep an independent example of the expected result in the project tests.
- Deliver a complete path first. When a promise stays, replay the same plausible fault against old and remaining coverage. Verify the replacement detects it before removing protection. A check that never detected it provides no evidence for that promise. Confirm other responsibilities before deleting it. Follow project approvals for promises that end.
- **Why:** a bolted-on requirement leaves two designs in one place, and every later change pays for both.
- **Enforced by:** rule only.

## 34. Model the Domain (`model-the-domain`)

Put the domain in a data structure instead of scattering it across conditionals. The right structure makes invalid states unrepresentable and deletes branches.

- **When:** writing stateful logic, or code that branches a lot or repeats a shape assumption across files.
- **Action:** Replace coupled flags with valid states and explicit transitions.
- A state machine instead of scattered booleans, phases or lifecycle checks; a typed model instead of loose parameters or repeated shape assumptions; a table, registry or discriminated union instead of branching spread across files; a reducer or command and event model instead of ad hoc mutation.
- Organize a module around one body of domain knowledge, not around steps such as load, validate, save: execution order is not ownership.
- When nothing fits, write down what the code must never allow (such as a missing or unverified result that looks complete) and how the data is read, and find the structure that encodes exactly that.
- Do not force an abstraction: boring code is fine when the shape is clear, local and unlikely to grow.
- You skipped this when a new feature grows an if/else chain by one branch, a second boolean must stay in sync with the first, or modules named after phases repeat the same domain rules.
- **Why:** choosing the structure now is cheap; recovering it later reads as a refactor and gets deferred.
- **Enforced by:** rule only; `formal-verification` checks a project's riskiest state model when one exists.

## 35. Boundary Discipline (`boundary-discipline`)

Validate, narrow types and handle errors where data enters the system: CLI arguments, config files, environment, storage, external APIs, network protocols. Inside, trust the types and do not re-validate.

- **When:** wiring validation, error handling or framework adapters.
- **Action:** Parse and validate external inputs once, at entry.
- Parse raw data into domain types at the boundary; validate config when it is parsed, not deep in the logic. Reject a malformed response before it advances state, and never read missing data as empty. Follow `no-fallbacks`.
- Expose domain concepts across the boundary, not its private representation: do not re-export transport, storage or framework types.
- Keep general mechanism inside and special-case policy at the edge. Business logic lives in pure functions; the shell around it is thin and mechanical.
- Ask: is this data crossing a boundary right now? If not, the check is redundant. Can this be a pure function the shell just calls? If yes, extract it.
- **Why:** one parse at the edge lets everything inside trust its types; checks scattered inside cost on every read and still miss the edge.
- **Enforced by:** rule only.

## 36. Type System Discipline (`type-system-discipline`)

Make the compiler reject impossible states, mismatched primitives and unhandled variants. Define errors and special cases out of existence rather than adding handlers for them.

- **When:** designing types or a signature, or writing code in any typed language.
- **Action:** Use distinct types and exhaustive cases for distinct domain values.
- **Make illegal states unrepresentable:** if you can write a comment explaining when a combination of fields is valid, use a sum type.
- **Brand semantic primitives:** a user id and an order id are both strings but must not be interchangeable: give each its own type, validate once at creation, trust it downstream.
- **External data is untyped until parsed:** payloads, JSON, CLI arguments, config, environment variables, database rows. Parse each at its boundary into the typed model.
- **Derive types from the schema that owns the shape** (OpenAPI, protobuf, GraphQL, a migration) instead of hand-writing a parallel type.
- **Exhaust variants:** a switch over a union handles every case, and adding a case breaks the build where it is unhandled.
- **Why:** a mismatched identifier or an unhandled case then fails at build time, before a user meets it.
- **Enforced by:** rule only. Each project encodes its own in types and lint under `encode-lessons`.

## 37. Experience First (`experience-first`)

When implementation convenience conflicts with the user's experience, choose the experience. The user is whoever consumes the work: the person using the UI, the colleague who imports the library, the next maintainer.

- **When:** product, UX or feature-scope tradeoffs, including developer-facing APIs.
- **Action:** Resolve scope tradeoffs around the outcome the user can complete.
- Every feature, control and option must justify itself; fewer, finished features beat many rough ones. A control that adds no decision goes.
- Prototype before committing: a design decision is cheaper in a throwaway sketch than in production code.
- Get the details right: transitions, alignment, feedback, error states and recovery.
- Tighten the core loop; a feature serves the central workflow or gets out of its way.
- **Why:** the user judges the finished task, not the implementation. Foundational thinking sets the order of the work; this sets its target.
- **Enforced by:** rule only; `ui-proposal` shapes a UI change on a rendered prototype before its code.
