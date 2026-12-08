# arena: measure candidates head-to-head before committing

An empirical lab for a backend, data, or architecture decision that is costly to undo. Candidates are built side by side, measured on one harness, and one wins on numbers, not on argument.

Copy these steps into your todo list.

## 0. Gate

Enter only when all 3 hold; otherwise use the Work loop or `make-me-realize`:

1. A one-way door (`doors`: schema, auth/tenant, core protocol, storage engine, major subsystem rewrite) or a reversal that costs weeks.
2. A measurable experiment that can actually discriminate between the candidates.
3. At least 2 structurally distinct shapes (`exhaust-the-design-space`), or an owner-approved performance or cost budget to beat.

## 1. Pre-register

Before coding any candidate, write down (`explain-the-number`): the hypothesis, the fixed dataset snapshot (its id or checksum), the exact metrics and how each is computed, the noise floor, and the stop rules. Commit it in the arena notes. No moving goalposts once results are in.

## 2. Shared harness first (`prove`)

- Build one correctness and benchmark harness on the base commit, before any candidate exists. Every candidate runs the same harness.
- Negative controls: prove the harness fails red on planted defects, including an N+1 query regression and, where the system is multi-tenant, a cross-tenant data leak. Revert each one. A harness that stayed green on a planted defect proves nothing.

## 3. Candidates in isolation (`isolate`)

- 1 to 3 candidate worktrees under `~/.cache/kitchen-arena/<topic>/`, never `/tmp` (on Linux it can be a RAM-backed tmpfs).
- Label every disposable container and volume `arena=<topic>`.
- Each candidate passes the full correctness harness before it is benchmarked.

## 4. Measure

- Run candidates strictly sequentially, never in parallel competing for CPU or IO, against the exact same frozen dataset snapshot.
- Warm up, then repeat each run enough times to measure the run-to-run noise floor of the baseline.
- A difference smaller than `2x` that noise floor is a tie, never a win.

## 5. Compare truthfully (`truthful-state`, `evidence`)

One table: candidate, each metric with exact numbers, correctness result. A failed, aborted, or missing run is `unknown` or `incomplete`, never interpolated or `0`. Label every claim measured (command + output) or inferred (`file:line`).

## 6. Select

Pick **1 base winner** plus at most **1 surgical graft** from another candidate. With a graft, re-run the full harness and the benchmark on the grafted code before declaring victory; the pre-graft numbers no longer count.

## 7. Clean up and prove it (`isolate`)

Remove every arena worktree, container, and volume; rerunning cleanup is harmless. Prove it with measured output:

```bash
git worktree list                                # no path under ~/.cache/kitchen-arena/<topic>/
docker ps -a --filter label=arena=<topic>        # empty, when containers were used
docker volume ls --filter label=arena=<topic>    # empty, when volumes were used
```

## 8. Hand off

Record in `decisions.md`: the winning approach, the key measured numbers, and why each rejected candidate lost. The one-way door itself still waits for owner approval (`doors`).

Principles: `prove`, `truthful-state`, `doors`, `evidence`, `isolate`.
