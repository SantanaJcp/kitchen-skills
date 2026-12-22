# arena: measure candidates head-to-head before committing

An empirical lab for a backend, data, or architecture decision that is costly to undo. Candidates are built side by side, measured on one harness, and judged on numbers, not on argument.

For a design comparison, start with the owner's outcome and one case where two plausible products differ. Resolve product choices before comparing implementations. If independent authors are authorized, give them the same constraints without a preferred solution.

## 0. Gate

Enter only when all 3 hold; otherwise use the Work loop or `make-me-realize`:

1. A one-way door (`doors`: schema, auth/tenant, core protocol, storage engine, major subsystem rewrite) or a reversal that costs weeks.
2. A measurable experiment that can actually discriminate between the candidates.
3. At least 2 structurally distinct shapes (`exhaust-the-design-space`), or an owner-approved performance or cost budget to beat (a one-way door still puts two structurally distinct options before the owner for approval).

## 1. Pre-register

Pick a unique `<run-id>` (such as `<topic>-<utc-stamp>`). Before coding any candidate, write `~/.cache/kitchen-arena/<run-id>/card.md` (`explain-the-number`): the hypothesis, the fixed dataset snapshot (id or checksum), the exact metrics and how each is computed, the warmup and repetition plan for the baseline noise floor, and the stop rules. No moving goalposts once results are in.

## 2. Shared harness first (`prove`)

- Build one correctness and benchmark harness on the base commit, before any candidate exists. Every candidate runs the same harness. Derive expected results independently. Keep the probes and earlier solutions out of candidate briefs.
- For an extensibility claim, reserve one realistic follow-up. Give fresh workers the same change on each result, without the original design advice. Check both behaviors. Count independent places a decision must change and record the extra author cost separately.
- Negative controls: prove the harness fails red on planted defects, including an N+1 query regression and, where the system is multi-tenant, a cross-tenant data leak. Revert each one. A harness that stayed green on a planted defect proves nothing.

## 3. Candidates in isolation (`isolate`)

- 1 to 3 candidate worktrees under `~/.cache/kitchen-arena/<run-id>/`, never `/tmp` (on Linux it can be a RAM-backed tmpfs).
- Label every disposable container and volume `arena=<run-id>` so concurrent studies on the same topic never collide.
- Each candidate passes the full correctness harness before it is benchmarked.

## 4. Measure

- Run timed benchmarks strictly sequentially, never in parallel competing for CPU or IO, against the exact same frozen dataset snapshot. Independent correctness runs may overlap. Concurrent work gives elapsed observations only, never a speed ranking.
- Warm up, then repeat each run per the card to measure the baseline's run-to-run noise floor.
- A difference smaller than `2x` that noise floor is a tie, never a win.

## 5. Compare truthfully (`truthful-state`, `evidence`)

One table: candidate, each metric with exact numbers, correctness result. A failed, aborted, or missing run is `unknown` or `incomplete`, never interpolated or `0`. Label every claim measured (command + output) or inferred (`file:line`).

## 6. Select

- If no candidate beats baseline by at least `2x` the noise floor, the leading candidates sit within `2x` the noise floor of each other, or key runs are `incomplete` or `unknown`, end without a measured winner: report a tie or `incomplete` aloud (for a tie, choose on simplicity or stop; never force a win).
- Otherwise pick **1 base winner** plus at most **1 surgical graft** from another candidate. With a graft, re-run the full harness and the benchmark on the grafted code before declaring victory; pre-graft numbers no longer count.

## 7. Clean up and prove it (`isolate`)

Remove every worktree, container, and volume for `<run-id>`; rerunning cleanup is harmless. Every listing command below must exit 0 and return no match (a failed listing is `unknown`, never clean):

```bash
git worktree list                                # exit 0; no path under ~/.cache/kitchen-arena/<run-id>/
docker ps -a --filter label=arena=<run-id>       # exit 0 and empty, when containers were used
docker volume ls --filter label=arena=<run-id>   # exit 0 and empty, when volumes were used
```

## 8. Hand off

Record in `decisions.md`: the outcome (winner, tie, or `incomplete`), the key measured numbers, and why each rejected candidate lost. A one-way door still presents two structurally distinct options for owner approval (`doors`).

Principles: `prove`, `truthful-state`, `doors`, `evidence`, `isolate`.
