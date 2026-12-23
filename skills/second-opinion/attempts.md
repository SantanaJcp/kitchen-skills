# Review attempts

Close the private audit ledger with one `jsonl` block, one line per reviewer run after adjudication. Failed, retried, fallback and lead-run passes each get a line. Round 2 appends to the same ledger. Records stay in the ledger, never in the owner reply, a repo, a PR or anything published.

```jsonl
{"attempt": "r1-1", "round": 1, "scope": {"mode": "diff", "base": "<full SHA 1>", "head": "<full SHA 2>"}, "author_model": "<author>", "requested_model": "<reviewer A>", "reviewer_model": "<reviewer A>", "elapsed_s": 412, "outcome": "completed", "gaps": [], "candidates": {"act_on": ["C1"], "pending": [], "decide": [], "noted": ["C3"], "dismissed": ["C2"]}, "recheck": {}}
{"attempt": "r1-2", "round": 1, "scope": {"mode": "diff", "base": "<full SHA 1>", "head": "<full SHA 2>"}, "author_model": "<author>", "requested_model": "<reviewer B>", "reviewer_model": "<reviewer B>", "elapsed_s": null, "outcome": "partial", "gaps": ["callers outside the diff"], "candidates": {"act_on": ["C1"], "pending": ["C4"], "decide": [], "noted": [], "dismissed": []}, "recheck": {}}
{"attempt": "r1-3", "round": 1, "scope": {"mode": "diff", "base": "<full SHA 1>", "head": "<full SHA 2>"}, "author_model": "<author>", "requested_model": "<reviewer C>", "reviewer_model": null, "elapsed_s": 30, "outcome": "failed", "gaps": null, "candidates": null, "recheck": {}}
{"attempt": "r2-1", "round": 2, "scope": {"mode": "diff", "base": "<full SHA 1>", "head": "<full SHA 3>"}, "author_model": "<author>", "requested_model": "<reviewer A>", "reviewer_model": "<reviewer A>", "elapsed_s": 95, "outcome": "completed", "gaps": [], "candidates": {"act_on": [], "pending": [], "decide": [], "noted": [], "dismissed": []}, "recheck": {"C1": "fixed"}}
```

- Keep every key. `null` means unknown, never zero or none.
- `attempt`: unique in the ledger. `round`: 1 or 2.
- `scope`: the pins from section 0. Design uses `head` and `paths` instead of `base`. Design+diff uses all three. Include the UI pins for UI. For separate authors on the same head, list the paths reviewed per author.
- `author_model`, `reviewer_model`: the exact models that ran. Use `null` if unverified, assumed for routing or mixed. `requested_model` attributes a run that never started.
- `elapsed_s`: measured seconds from launch to report or failure. Use the same clock. Never estimate it. Overlapping runs do not add up to wall time.
- `outcome`: `completed` covered all the round asked and has `gaps` `[]`. `partial` left a usable report and lists its `gaps`, or `null` when it never named its scope. `failed` left no usable report, so `gaps` and `candidates` are `null`.
- `candidates`: the merged ledger IDs this run raised, each once, under its final disposition. A shared ID sits in the same list for every run that raised it. `pending` also holds candidates no authorized check could settle. When evidence settles one, move it in every run.
- `recheck`: round 1 `Act on` IDs mapped to `fixed`, `not_fixed` or `unknown`. Never raise them again as candidates. An ID with no result is unverified, not fixed.

Derive counts from the lists. Count distinct IDs per ledger, not the sum over runs. IDs are local to one ledger. Compare reviewers only on the same scope and round, state the number of runs, and report failed and partial runs beside the rest. Empty lists mean no findings in the examined scope. These records measure what was raised and confirmed, never recall.
