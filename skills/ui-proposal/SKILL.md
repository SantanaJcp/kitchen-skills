---
name: ui-proposal
description: "Propose a new screen, redesign, or visual change as a local throwaway HTML prototype anchored to the project's DESIGN.md, pre-critiqued by another model, reviewed by the owner in tracked rounds, and frozen as an approved baseline before any production code. Use when I type /ui-proposal or $ui-proposal, or chef-mode routes a UI design request here."
disable-model-invocation: true
---

# ui-proposal

The owner decides on a rendered page with real data, not on a description or a poster. Nothing in production code changes until a variant is approved and frozen.

## 0. Anchor to reality

- Read the project's `DESIGN.md`: tokens or CSS variables, the mandatory viewport matrix, realistic data fixtures, and internal jargon the UI must never show.
- If `DESIGN.md` is missing, derive and write a minimal one from the running app and its stylesheets first. Never ask the owner for facts the repo holds.
- Capture the current screens of the area at the `DESIGN.md` viewports.
- Write an explicit inventory of existing routes, controls, and feature flags in the area. Any planned removal is named in the proposal; nothing is dropped silently.
- Note global legacy CSS rules (`body`, `button`, `input`, resets) that could bleed into the implementation.

## 1. Variant scope (never code first)

- **1 proposal** for an incremental change or one that follows a clear existing pattern, unless it removes behavior or a control users rely on (a one-way door under `doors`, which always takes 2 structurally distinct options).
- **2 structurally distinct variants** for a new screen or a redesign. Two by default; never 3 or more unless the owner asks, and never cosmetic-only swaps (`exhaust-the-design-space`: variants differ in structure, flow, or information hierarchy).
- All variants share the exact same realistic data, copy, and assets, including `0` rows, `1` row, dense (25+ rows), and long text, so the comparison is fair.

## 2. Local throwaway prototype

Write `docs/design/<area>/proposal.html`: one self-contained HTML file that links the project's real tokens or stylesheets where it can.

- Never use static poster or art tools, never treat an external artifact URL as the source of truth, and never edit production app code before owner approval.
- Every reviewable state is URL-addressable: `?v=a|b&state=empty|one|dense|error`, including open drawers, modals, and errors. Nothing depends on hover-only state.
- Every commentable region carries `data-ann="<id>"` with a stable, unique id.
- The head carries `<meta name="ann-rev" content="r<n>">`; increment `<n>` on every revision the owner will see.
- An in-place switcher (keys `1`/`2` or chips) flips variants and preserves scroll position. No scaled side-by-side boards: they distort density.
- Copy the kitchen's [`annotate.js`](annotate.js) next to `proposal.html` and load it with `<script src="./annotate.js" defer></script>`. It adds the variant and state chips (states from `<meta name="ann-states" content="empty,one,dense,error">`), and lets the owner click a `data-ann` region or drag a box, type or dictate a note, and export notes as Markdown, JSON, and an `#ann=<base64url>` hash. It never records audio and writes nothing outside the browser.

## 3. Pre-critique before the owner looks

- Render every variant x `DESIGN.md` viewport x state with headless Chromium (`--screenshot`, `--window-size=<w>,<h>`) into `docs/design/<area>/captures/r<n>/`, and write `docs/design/<area>/captures/r<n>/manifest.json` listing each capture's file, `url`, `viewport`, `state`, `rows`, and `ann_rev`.
- Self-check the PNGs against the contract above and the inventory from step 0.
- Run **1 round** of `second-opinion` in **UI** mode with target `design proposal` (`captures/r<n>/manifest.json`, proposal PNGs, `DESIGN.md`, current-app captures). Fix confirmed P0/P1 findings and re-render before the owner sees anything.

## 4. Owner review and resolution rounds

Present, in one short message:

1. A read-only URL served by `python3 -m http.server 0 --bind 127.0.0.1 --directory docs/design/<area>`. Never bind `0.0.0.0`.
   - In T3 Code, open it with `preview_open` using `target: { kind: "environment-port", port }`.
   - Outside T3, expose it through `tailscale serve --bg --https=<port>` or `ssh -L`. Stop the server and remove the serve rule when the round ends.
2. The current `ann-rev`.
3. A three-line summary of the variants and what differs.
4. Mobile-glance PNGs (narrowest `DESIGN.md` viewport, dense state).
5. The single decision needed, numbered, with your recommendation.

On each feedback round:

- The owner pastes the exported Markdown and JSON into the thread. Write the JSON to `docs/design/<area>/notes/round-<n>.json` unchanged.
- Render one PNG per note: headless Chromium `--screenshot --force-device-scale-factor=2 --window-size=<w>,<h>` (the note's `viewport`, so its `bbox` lands where the owner drew it) on `proposal.html?v=<v>&state=<state>#ann=<base64url>&focus=<id>`. Playback is read-only and shows a red `data-ann-error` banner on a malformed or stale payload; never use a PNG that shows it.
- Reject notes made against a stale revision aloud (their `ann-rev` differs from the current one) and ask for them again on the current one.
- Close every note ID in a **resolution table**: `done` (with an after-screenshot path), `rejected` (with the reason), or `question` (asked back to the owner). No round closes with an open ID.

| Note | Region (`data-ann`) | Status | Evidence or reason |
|---|---|---|---|
| n1 | `filters` | `done` | `captures/r3/a-390-dense.png` |

- If round 3 still brings structural redesign notes, stop patching. Re-propose from step 1 and say which premise failed (`attack-the-premise`).

## 5. Freeze the approved baseline

Once the owner approves a variant:

- Freeze `docs/design/<area>/approved/`: the approved HTML at that `ann-rev` with any linked project stylesheets, tokens, or local assets inlined or snapshotted inside `approved/` (so later stylesheet edits never alter how the frozen reference renders), rendered PNGs of the chosen variant across every `DESIGN.md` viewport and state with their `manifest.json`, and the closed resolution tables.
- Commit `approved/` plus a one-line `decisions.md` entry (area, variant, `ann-rev`, `approved/` path) as the **first commit** on the implementation branch, before any production code; cite the resulting `<freeze-sha>` in the PR body and verification checks.
- Implementation PRs never edit `approved/`. Prove it against the pinned PR head with `git diff --quiet <freeze-sha> <head> -- docs/design/<area>/approved/` (exit 0); a change to the approved design goes back through step 4 as a new round.
- The implementation PR's `second-opinion` UI review uses `approved/` as its reference.

## Reply

Lead with the decision needed or the approved variant and freeze SHA. Label each claim measured (command + output, PNG path) or inferred (`file:line`). List open note IDs as zero, or the round is not closed.

Principles (the kitchen's PRINCIPLES.md): `owner-attention`, `design`, `doors`, `evidence`.
