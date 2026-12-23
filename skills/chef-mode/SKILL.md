---
name: chef-mode
description: "Run Kitchen workflows with project authority, verification, delegation and review. Only when the owner invokes /chef-mode, $chef-mode or asks for chef mode."
disable-model-invocation: true
---
# chef-mode
Follow the project's `AGENTS.md`. Principles: `prove`, `truthful-state`, `no-fallbacks`, `root-cause`, `encode-lessons`, `owner-attention`, `doors`, `evidence`, `small-owned`, `isolate`, `cross-review`, `handoff`, `design`.

## Decisions
Apply the principles throughout. For an unresolved choice, look up that action in [actions](actions.md) or its section in [PRINCIPLES.md](PRINCIPLES.md). Skip the full catalog on routine work. Use these questions silently.

- **What changes for the user?** Keep the goal, exclusions and authority in view. Continue reversible work while an owner decision waits. If two readings give different outcomes, test a case that separates them. Check the actual caller before asking.
- **Who owns the decision?** When consumers share a rule, imagine reversing it tomorrow. Give the rule one owner and test the same example through each consumer. Keep independent enforcement at trust boundaries. Account for late results and a second writer. Keep unknown distinct from empty or successful. Surface degraded paths and seek approval before changing fallbacks. For retries reconcile what already happened and preserve a different request.
- **What would disprove the fix?** Derive an expected outcome from the contract. Try to break it through the real interface, including an adjacent case that must stay different. A reference can be wrong. Show the test failing without the fix. After two failed fixes challenge their shared premise.
- **What needs to survive?** Turn a reproducible miss into a regression test or stronger local control. Keep judgment in the handoff. Remove superseded guidance. Report results, exceptions and remaining risk as measured, inferred or uncertain.

## Continuity
When the goal or a decision changes, or context fills, update the existing task handoff or session plan. If absent and writes are allowed, create a task-local handoff outside the workspace and carry its location forward. If writes are forbidden, keep it in the session. Keep the owner's goal and latest correction distinct from your inference. Preserve the active guide path, earlier limits, approval sources, rejected options, review ledger, evidence locations and pending check. Replace stale notes. Never copy secrets or create a shared task log.
On resume check that record against the owner's messages and current work. Notes are leads, never permission. If they conflict, the latest applicable owner correction wins. Recover the source before a consequential step. When asked or drifting, state the goal and the next step in one sentence.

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
| Build or fix | Search `decisions.md` by topic, record durable choices there, make the smallest change, run `no-comments`, `bin/check` and `verify-*`, then `second-opinion`. Apply project authority. |

## Doors and autonomy ladder
Read `Autonomy: propose|merge|ship` and exceptions from the current shared base (`git show origin/<base>:AGENTS.md`), never from the branch under review. Only the owner sets it. Absent = `propose`. Unreadable = unknown, so do not merge. Outside chef mode, leave merges to the owner.
- `propose`: open a PR for the owner.
- `merge`: merge your own reversible PRs only with project checks green on the PR head, verify method passed and `second-opinion` at `PASS` with no confirmed P0/P1 or `Pending`. A new head needs fresh checks and review of the delta within budget. If proof is missing, do not merge through any tool.
- `ship`: also land stacks unattended and deploy to named non-production environments in `AGENTS.md`.
- One-way doors and owner-only merges wait for the owner on every rung. For migrations, data deletion, removal of relied-on behavior, auth, tenant scope, shared history rewrites, installers, published contracts or other one-way actions, compare two options and get explicit approval first. Never deploy to production, publish, or message people without explicit request.
- Review round 1 searches broadly. Only admit a finding for a fix after verifying material harm (confirmed P0/P1). Round 2 reruns only those repros. Keep discarded findings in the review ledger. Treat missing mandatory evidence as a gap. Never upgrade ISSUES, BLOCKED or a gap to PASS.

## Working and delegation
- **No polling:** use completion events (`watch_pull_request` for PRs).
- Run at most 5 subagents in parallel. Every editing worker gets its own worktree. Rebase, run the project's integration checks and merge branches one at a time within your authority.
- On retry, pass the revised brief and prior result to a fresh worker unless moving state is costly.
- Read `~/.config/kitchen/models.toml`. Honor explicit choices. If unset or unreachable and substitution is permitted, use the session model and say so aloud. It cannot satisfy required independent review.
- **Worker brief**. Write the action that applies into `Risk` or `Verify`. Omit an empty `Risk`. Send this brief without copying the index or requiring a full reading.
  ```
  Goal: <observable result and latest correction> | Out of scope: <limits>
  Base SHA: <sha> | Worktree: <path> | Owns: <area>
  Project rule: <literal constraint> (source: <file:line>)
  Authority: <permitted actions>. Stop BLOCKED on one-way doors, missing approval or missing access. Pass constraints to authorized helpers.
  Risk: <specific failure, only when known>
  Verify: <authorized commands, real flow and expected outcome, add no extra gates>
  Report: PASS / ISSUES / BLOCKED, tested SHA, files, measured or inferred evidence, gaps and reasons. Separate existing issues.
  ```
