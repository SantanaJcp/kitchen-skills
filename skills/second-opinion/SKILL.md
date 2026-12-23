---
name: second-opinion
description: "Review a diff, design or UI across model vendors. Use before opening or merging a PR, for requested reviews, and on auth, tenant, sync, data or migration changes."
disable-model-invocation: true
---

# second-opinion

Reviewers search broadly. The lead verifies the impact before requesting fixes.

## 0. Author and mode

- Identify the author and vendor (`claude`, `codex` for OpenAI/GPT, `gemini`) from attribution, brief or delegator. If unknown, assume your own model and vendor.
- Delegated reviewer? Review and return without launching reviewers.
- **Diff** pins full base and head SHAs. Run `git diff --stat <base>...<head>` and reject an empty diff. **Design** pins files or folders at a SHA. **Design+diff** reports each separately.
- **UI** (PR) pins both SHAs, `approved/` or current-app baseline and capture `manifest.json`. For proposals pin the rendered PNGs, `DESIGN.md` and current-app captures.

## 1. Reviewers (one run per reviewer)

Read the author's vendor-specific `[[reviewer.<vendor>]]` panel in `~/.config/kitchen/models.toml`. Before dispatch, note the time and the exact scope for each reviewer. Record the completion or failure time as it arrives. If writes are forbidden, keep the record in the session and omit file links.

- **One ledger per review.** On first use, create a fresh private temporary directory `$DIR` outside the repo. For an explicitly measured pilot, use a unique private directory under `${KITCHEN_STATE:-$HOME/.local/state/kitchen}/reviews` outside the repo instead. Keep the path in the handoff. On retry or round 2, reuse the verified original ledger. If missing, mark the gap and recover the original IDs before claiming a recheck.

- Check the model's vendor, not the provider. Refuse same-vendor entries even across providers (`claude-*` including Fable, `gpt-*` or `codex`, `gemini-*`).
- For UI first filter `[[ui_reviewer]]` by model vendor. Dropping an ineligible entry is not a failure while another cross-vendor entry survives. If none remains eligible and reachable, disclose the switch to `[[reviewer.<vendor>]]`.
- Run one pass per reviewer in parallel. If already cross-vendor, fill one slot yourself. Before each attempt, including retries and fallback, assign a fresh ID unique in this ledger (e.g. `attempt=r1-1`, letters, digits and hyphens only). When permitted, save each result as `$DIR/review-$attempt.md` and link it to that ID. Never overwrite a report.
- **T3 Code**. Use `orchestrator_capabilities` to match accounts. Launch one async `delegate_task` per reviewer with role `review`, distinct `clientRequestId` and exact `target.model`. Map `effort` for `claudeAgent`, `reasoningEffort` for `codex`, `thought_level` for `antigravity` and `tier` where supported. Verify the executed model's vendor before crediting a cross-model review.
- **CLI**. When report files are permitted, use `codex exec --skip-git-repo-check -s read-only -o "$DIR/review-$attempt.md" "<prompt>"` or `claude -p "<prompt>" > "$DIR/review-$attempt.md"`. Use T3 for providers without a read-only CLI.
- **Fallback**. For an empty or unreachable panel or failed run, use the session model for the missing slot only if allowed (`review-$attempt.md`, `no-fallbacks` exception). Honor explicit model choices and runtime restrictions. Disclose each error. Missing or empty reports and missing required independent review belong in Pending.

## 2. Single reviewer prompt

Fill once per reviewer.

```
You are reviewing a <code change | design | design+diff | UI>. Review only; do not edit files.
Intent: <two lines>
Originating request: <quoted request>
Repo: <path> | Pinned: base <full SHA>, head <full SHA>; inspect `git diff <base>...<head>` (or Design files at <SHA>).
Checkout: read at pinned head only (<worktree> or `git show <sha>:<path>`). Do not switch branches in a shared checkout.
Forbidden: edits, commits, checkout/switch, reset, stash, push, merge, installs, deploys, migrations, mutating network calls.
Authorized tests: <exact commands or "none">. Project rules: <repo>/AGENTS.md.
Principle catalog: <accessible absolute path to ../chef-mode/PRINCIPLES.md relative to this skill, or applicable entries for a remote reviewer>.

Trace real callers beyond the diff and report every credible defect (P0-P3), minor ones included.

Apply all three lenses in one pass:
- Skeptic: inputs, states, or orderings that break; blast radius beyond the diff (callers, consumers, config, shared state); swallowed errors; unproven claims (verify key safety claims by running authorized code); tests or checks that pass on broken behavior or assert implementation or recomputed expectations.
- Architect: structural fit, leaking responsibilities, scale, concurrency, or ordering assumptions.
- Minimalist: what can be deleted, single-call abstractions, reader load (>3 files to trace a value).

Read and cite the most specific principle id that fits. The catalog has 37 ids under 13 themes: `prove`, `truthful-state`, `no-fallbacks`, `root-cause`, `encode-lessons`, `owner-attention`, `doors`, `evidence`, `small-owned`, `isolate`, `cross-review`, `handoff`, `design`.

Report separate sections:
## Standards (rule violations; cite the rule)
## Request (wrong or unrequested behavior, unmet requirements, missing mandatory evidence including live drive and assertion for changed behavior in a verify feature map)
## Design (design and design+diff only)
## UI (UI mode only)

Give `file:line`, precondition, reachable path, harm and evidence (measured command and result or inferred from code). Mark P0/P1 as BLOCKER. Skip style nits. When clean, say "no findings" and the scope you examined.
```

In UI mode, append this block to the prompt:

```
Target: <PR implementation | design proposal>.
Captures: <dir>/manifest.json. Approved reference: <approved/ at SHA | current-app baseline at SHA | DESIGN.md + current-app captures (proposal)>.
For PR parity every `sha` must equal `head` and every `url` must be an app route with served-instance proof (doctor or live build SHA) of `head`. Any missing proof, wrong SHA or `*-preview.html` leaves parity `BLOCKED`, never `PASS`. On a design proposal compare rendered PNGs to `DESIGN.md` and current-app captures. Make no implementation parity claim.
Rubric, per `viewport`, `state` and `rows` in the manifest:
1. Parity with the approved reference (or fit with `DESIGN.md` and current-app flow on a proposal).
2. Inventory of routes, controls, and feature flags; a silent removal is a finding unless approved.
3. Real data and layout: 0, 1, and dense rows, long text, horizontal overflow, scrollbars, on-screen keyboards.
4. Interaction states: target size, focus, hover-only controls, loading, empty, error.
5. Accessibility: contrast and labels.
6. Consistency with adjacent flows, and legacy global CSS leaking in.
Every UI finding cites the PNG path, viewport, state, element or bbox, a concrete failure path, measured or inferred, and the principle id.
```

## 3. Budget and lead adjudication

- **Two-round budget per PR:** round 1 is the open review above. Round 2 reruns **only** round 1's confirmed P0/P1 (`Act on`) repros against the fixes.
- **UI review budget** is separate. Use 1 round for a design proposal and 2 rounds for a PR. Recheck only confirmed P0/P1 fixes and recapture the same matrix for regressions. Owner sampling is separate.
- Merge duplicates across reviewers into one candidate per cause. Check each against the pinned head.
  1. **Reachable flow:** trace the real caller or captured state.
  2. **Precondition:** can it pass the nearest guard?
  3. **Evidence:** command and result or inference from `file:line`.
  4. **Harm:** who is affected and how badly?
  5. **Scope:** new regression, unmet request or existing issue?
- If one missing fact decides a credible severe candidate, run the smallest authorized check. If no authorized check can settle it, record it in Limits as `BLOCKED`.
- After merging duplicates, keep each reviewer's original severity and record the final severity and disposition with its reason (`confirmed`, `raised`, `lowered`, `dismissed`). Elevate material harm even from P2/P3.
- Classify the result.
  - **Act on** (P0/P1) requires confirmed material harm only. Fix a major functional failure, serious security risk, data loss or significant performance regression.
  - **Pending:** unmet explicit requirements and missing mandatory tests or evidence. Resolve separately before merge. Until verified, report `ISSUES` or `BLOCKED`, never `PASS`.
  - **Decide:** number owner-only choices and recommend an option. Required approval still gates action.
  - **Noted** for minor facts, **Dismissed** for refuted or irrelevant claims.
  - Both create no work: style, preference, and speculation never become a task.

## Reply

- **Owner reply**. Send only material issues, pending requirements and decisions. Use this order: Verdict; Act on; Pending; Decide; Limits (reversibility, blast radius, open risks, evidence limits, missing reviewers). Omit empty sections.
- **Verdict** includes mode, SHAs and scope examined. Start with `not a cross-model review` and the errors on fallback. Use `ISSUES` for required changes, `BLOCKED` for unresolved serious risks or unavailable required proof. `PASS` with no findings is a valid close once required checks are green and no blockers remain.
- **Audit ledger**. When writes are allowed, link `$DIR/ledger.md` with each candidate's ID, axis, source, original severity, final severity, disposition and reason, evidence and principle ID (including Noted and Dismissed). Record author, vendor and reviewers run with route, model, effort, tier and reports. Append [one private record per review attempt](attempts.md), including failed runs. Deduplicate by cause across reviewers. Rechecks update outcomes without counting the original again.

Never upgrade `ISSUES`, `BLOCKED`, `Pending`, or missing evidence to `PASS`: a `BLOCKED` UI parity gate keeps the Verdict `BLOCKED` and blocks merge even when `Act on` is empty. Change no code during the review unless asked.

Principles (the kitchen's PRINCIPLES.md): `cross-review`, `evidence`, `no-fallbacks`, `truthful-state`, `owner-attention`.
