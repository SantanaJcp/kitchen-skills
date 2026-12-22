# init: set one repo up for agents

The owner chooses the guardrails; you build and prove them on a branch, in one pull request the owner merges. Per repo, never automatic: only the repo you were pointed at. The guard you add runs in this repo only.

Copy these steps into your todo list.

## 0. Where

You need the kitchen on this machine: `kitchen` on PATH and this playbook's starting points next to it. If it is missing, follow the Install section in the [README](../../../README.md) with approval or report BLOCKED.

Work in a worktree on a new branch `kitchen/init` from the shared base: in T3 Code `t3_thread_launch` with a worktree `workspaceStrategy`, elsewhere `git worktree add -b kitchen/init <path> origin/<base>`. Never in the owner's checkout. Unknown base: ask; never guess.

## 1. Read what is there; write nothing

- The stacks and their manifests, and the commands the team really runs: CI workflows, package scripts, Makefile, README.
- Hooks: `git config core.hooksPath`, `.githooks/`, `.husky/`, pre-commit config; a secret scanner.
- Agent files: `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json`, `.codex/`, `decisions.md`, `.agents/skills/verify-*`, `bin/check`.
- `.gitignore` rules that would hide a new file (a .NET `bin/` rule hides `bin/check`).
- Branch protection, read-only: `gh api repos/<owner>/<repo>/branches/<base>/protection`.

## 2. Ask once

One message of numbered questions. For each: what is there today, one sentence on what yes does, your recommendation. Leave out a piece that already exists and works; say so in one line instead.

1. **Guards.** `kitchen guards .` installs `kitchen-guard` (blocks `--no-verify` / `-n` / `core.hooksPath`, recursive `rm` outside temp/scratch, pushes to shared branches) and `chef-mode-after-compact` into `.kitchen/hooks/`, wired from `.claude/settings.json` and `.codex/hooks.json`. Recommend yes.
2. **Check contract.** `bin/check` with the tiers `commit` (seconds to a minute), `integrate` (everything a merge needs), `nightly`, and `verify-tree`, and `--list`; from [check.sh](init/check.sh), filled with commands this repo really runs. Recommend yes.
3. **Pre-commit hook.** `.githooks/pre-commit` from [pre-commit.sh](init/pre-commit.sh): a secret scan on the staged changes, then `bin/check commit`. Recommend yes when the commit tier takes under a minute.
4. **Verify method.** `.agents/skills/verify-<repo>/` from [verify/](init/verify/), with a feature map and a guard test that fails when an entry point is missing from it. Recommend yes when the repo has a UI, an API, or a CLI to drive.
5. **AGENTS.md.** A `## Verify` section naming `bin/check` and the verify skill, and `Autonomy: propose` or `Autonomy: merge` (from chef-mode's ladder), followed by "It applies in chef mode (`/chef-mode`); outside it, open the pull request and leave the merge to the owner." Recommend `propose` until the owner has seen the guardrails work.
6. **decisions.md.** From [decisions.md](init/decisions.md), with each one-way door below as an owed `- [ ]`. Recommend yes when it is missing.
7. **Formal check** (optional). Offer only when the repo has concurrency, retries, ordering, permissions, money, or sync; otherwise omit. Today: any `formal-<area>` skill and the promise to check (`file:line`). If yes: follow `formal-verification` on its own branch after this PR.
8. **UI guardrails** (optional). Offer only when the repo has a UI; otherwise omit. Yes writes `DESIGN.md` (tokens or CSS variables, a mandatory viewport matrix, realistic data fixtures, forbidden internal jargon), adds mechanical guard tests (no horizontal overflow, touch targets at least 44px, dark/light scrollbar parity, and the freeze check `git diff --quiet <freeze-sha> <head> -- docs/design/<area>/approved/`), and adds the optional `$V shots` to the verify skill. Recommend yes when the repo has user-facing screens.

One-way doors are printed, never run: a ruleset or branch protection requiring the check on the shared base, with the exact `gh api` command. They go in the pull request body as numbered decisions.

## 3. Build what was answered yes

- `bin/check`: every command is one you ran in this repo and saw pass; nothing guessed stays in. Keep `commit` fast; put full builds and slow suites in `integrate`.
- For an approved verify method, start with one consequential user path. In the target project's `.agents/skills/verify-<repo>/features/README.md`, link the check and its independent expectation. Use the [feature map template](init/features-README.md) as a read-only example. Reuse working checks.
- Long runs print progress while work continues.
- A file `.gitignore` hides gets a `!` exception in `.gitignore`, not `git add -f`.
- Guards: `kitchen guards .`, then `kitchen guards . --check` must print OK.

## 4. Prove it

Prove each piece the owner said yes to; a piece they declined has nothing to prove.

1. Check contract: `bin/check commit` green twice in a row from a clean tree.
2. Check contract, negative control: introduce a defect the commit tier promises to catch in a disposable copy. Run `bin/check commit` and require failure for that reason. Revert the defect and prove green. An unrelated failure leaves this unproved.
3. Check contract: `bin/check integrate` green once.
4. Pre-commit hook: in a disposable copy set `git config core.hooksPath .githooks`, plant and stage a defect the hook targets, then run `git commit`. The hook must refuse it for the expected reason. Discard the copy.
5. UI guardrails: `$V shots <feature>` writes `manifest.json` (with served-instance verification) against the running app built at `HEAD`, and each UI guard test must fail red on a planted defect (an overflowing element, a 30px target, a committed change to `approved/`) before you revert it.
6. Guards: pipe `{"tool_name":"Bash","cwd":"<repo>","tool_input":{"command":"..."}}` into `.kitchen/hooks/kitchen-guard` for `git push origin HEAD:<base>`, `git commit --no-verify -m x`, and `rm -rf /x` and see exit 2 on each.

7. Verify method: run the mapped path on the correct revision. In isolation change the result a user receives, keep the expected result fixed and confirm the mapped check rejects that difference. Restore and rerun. Share evidence with step 2 when the same check and fault cover both.

Keep the revision, scope, commands, observed results and remaining gaps together in the pull request.

## 5. Hand it over

Commit the work on `kitchen/init`, push the branch, and open the pull request to the base. Its body: what was added and why, the evidence from step 4, the one-way doors as numbered decisions with their commands, and two lines for the owner: Claude Code loads the guards in a session started at the repo root; in Codex, trust the project and open `/hooks` once to approve them. The owner merges this pull request, whatever the rung.

Report PASS, ISSUES, or BLOCKED with that evidence, and the decisions the owner owes.
