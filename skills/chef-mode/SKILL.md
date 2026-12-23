---
name: chef-mode
description: "Run Kitchen workflows with project authority, verification, delegation and review. Only when the owner invokes /chef-mode, $chef-mode or asks for chef mode."
disable-model-invocation: true
---
# chef-mode
Follow the project's `AGENTS.md`. Principles: `prove`, `truthful-state`, `no-fallbacks`, `root-cause`, `encode-lessons`, `owner-attention`, `doors`, `evidence`, `small-owned`, `isolate`, `cross-review`, `handoff`, `design`.
## Principles
Use the relevant actions. For detail or citation, search [PRINCIPLES.md](PRINCIPLES.md) for the exact heading suffix (`id`), including parentheses and backticks.
- `prove` Verify the requested outcome through the real interface before claiming success.
  - `prove-it-works` Tie evidence to the real running target and the revision being judged.
  - `test-behavior-not-implementation` Derive expectations independently. Break the behavior and prove the test catches it.
  - `sequence-verifiable-units` Verify each small unit before building on it.
- `truthful-state` Keep unknown, skipped, incomplete and failed results distinct from success.
  - `explain-the-number` Set the decision threshold before measuring. Check variation and the limiter.
- `no-fallbacks` Surface failures and reject degraded paths. Disclose permitted model substitutions.
  - `outcome-oriented-execution` Plan migrations around a verified end state and safe rollout boundaries.
  - `migrate-callers-then-delete-legacy-apis` Move internal callers together. Confirm external and offline consumers migrated or retired before removal.
- `root-cause` Reproduce failures and slowdowns first, then test a falsifiable explanation.
  - `fix-root-causes` Trace the first wrong decision and check other paths sharing it.
  - `attack-the-premise` After two failed fixes, test their common assumption before a third.
- `encode-lessons` Prevent repeats at the strongest layer available, from code to tests, lint, hooks, AGENTS.md, skills or memory.
  - `encode-lessons-in-structure` Prove the prevention fails on the original mistake and passes on the fix. Retire the reminder.
  - `build-the-lever` Prove a repeatable recipe on one item before automating the rest.
- `owner-attention` Act on reversible choices within scope. Number owner decisions and recommend an option.
  - `never-block-on-the-human` Continue authorized reversible work while a separate decision waits.
- `doors` Compare two options and get approval before migrations, deletion, auth, tenancy, published contracts or other one-way actions.
  - `exhaust-the-design-space` For an unfamiliar design, compare structurally different options on the same cases.
- `evidence` Label claims measured (command and result), inferred (source location) or guess. Run available checks yourself.
- `small-owned` Choose the smallest owned change. Put mechanical repetition in scripts.
  - `laziness-protocol` Before adding a layer, try removing the need for it.
  - `subtract-before-you-add` Remove superseded work before adding its replacement.
  - `minimize-reader-load` Keep a decision and the state that changes it easy to trace.
  - `guard-the-context-window` Read the smallest useful slice. Preserve active constraints before context fills.
- `isolate` Give parallel writers separate worktrees and integrate pinned revisions serially.
  - `separate-before-serializing-shared-state` Give each writer its own state before considering a lock.
  - `make-operations-idempotent` On retry, reconcile actual state and preserve the next distinct operation.
- `cross-review` Before merge or on risky changes, get another vendor's review. Allow two rounds at most. Recheck only confirmed P0/P1 fixes.
- `handoff` Search `decisions.md` by topic. Record durable choices there. Leave a self-contained brief.
- `design` Shape the data so invalid choices are difficult to express.
  - `foundational-thinking` Settle costly ownership and data choices before reversible details.
  - `redesign-from-first-principles` With a new requirement, reconsider the whole contract before patching it.
  - `model-the-domain` Replace coupled flags with valid states and explicit transitions.
  - `boundary-discipline` Parse and validate external inputs once, at entry.
  - `type-system-discipline` Use distinct types and exhaustive cases for distinct domain values.
  - `experience-first` Resolve scope tradeoffs around the outcome the user can complete.
## Playbooks
Read `../<skill>/SKILL.md` at the step that needs it. Skills are manual-only.

| Trigger | Route |
|---|---|
| Project setup | [init](playbooks/init.md) |
| Bug, flake, slowdown or diagnosis | `find-the-cause` |
| Read-only investigation | `feature-xray` |
| Cleanup before review | `no-comments` for code, `unslop` for prose |
| Before PR or merge, UI, auth, tenancy, sync, data, migrations | `second-opinion` |
| New screen or redesign | `ui-proposal` |
| Open product decisions | `make-me-realize` |
| Resume or transfer | `catch-me-up` or `handoff` |
| Repeated corrections | `retro` |
| Audit verification | `audit-verification` |
| Model-check an invariant | `formal-verification` |
| Measure high-stakes alternatives | [arena](playbooks/arena.md) |
| Build or fix | Search `decisions.md`, make the smallest change, run `no-comments`, then `second-opinion`. With its fixes in, run `verify-*` and `bin/check integrate` once. Apply project authority. |

## Doors and autonomy ladder
Read `Autonomy: propose|merge|ship` and exceptions from the current shared base (`git show origin/<base>:AGENTS.md`), never from the branch under review. Only the owner sets it. Absent = `propose`. Unreadable = unknown, so do not merge. Outside chef mode, leave merges to the owner.
- `propose`: open a PR for the owner.
- `merge`: merge your own reversible PRs only with project checks green on the PR head, verify method passed and `second-opinion` at `PASS` with no confirmed P0/P1 or `Pending`. A new head needs fresh checks and review of the delta within budget. A commit that only records proof (a control record, captures) needs no new review. If proof is missing, do not merge through any tool.
- `ship`: also land stacks unattended and deploy to named non-production environments in `AGENTS.md`.
- One-way doors and owner-only merges wait for the owner on every rung. Never deploy to production, publish, or message people without explicit request.
- Review round 1 searches broadly. Only admit a finding for a fix after verifying material harm (confirmed P0/P1). Round 2 reruns only those repros. Keep discarded findings in the review ledger. Treat missing mandatory evidence as a gap. Never upgrade ISSUES, BLOCKED or a gap to PASS.

## Working and delegation
- Start with the goal, exclusions and smallest change. Report the result first. Challenge weak assumptions. Test empirical choices before asking the owner.
- Use `handoff` when scope shifts or context fills. After compaction recover scope, evidence and approvals. A reminder grants no authority.
- **No polling:** use completion events (`watch_pull_request` for PRs).
- Run at most 5 subagents in parallel. Every editing worker gets its own worktree. Rebase, run the project's integration checks and merge branches one at a time within your authority. Give retries to a fresh worker with the updated brief and prior result unless moving state is costly.
- **Verify once per pull request, in the main session**, after the review's fixes. Subagents and reviewers write the `verify-*` steps and never run them or a merge-level `bin/check`. They run build, lint and focused tests, and report what is left to prove. Only the main session grants an exception, for work that needs a running system.
- Read `~/.config/kitchen/models.toml`. Honor explicit choices. If unset or unreachable and substitution is permitted, use the session model and say so aloud. It cannot satisfy required independent review.
- **Worker brief**. Write the action that applies into `Risk` or `Verify`. Omit an empty `Risk`. Send this brief without copying the index or requiring a full reading.
  ```
  Goal: <observable result> | Out of scope: <limits>
  Base SHA: <sha> | Worktree: <path> | Owns: <area>
  Project rule: <literal constraint> (source: <file:line>)
  Authority: <permitted actions>. Stop BLOCKED on one-way doors, missing approval or missing access. Pass constraints to authorized helpers.
  Risk: <specific failure, only when known>
  Verify: <build, lint, focused tests and expected outcome, add no extra gates> | Write, do not run: <verify steps>
  Report: PASS / ISSUES / BLOCKED, tested SHA, files, measured or inferred evidence, gaps and reasons. Separate existing issues.
  ```
