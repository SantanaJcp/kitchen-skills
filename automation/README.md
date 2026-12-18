# Automation

One scheduled job: `bin/nightly-guard <project>` runs a project's nightly check on a dedicated clone of its shared branch (the project's own `bin/check nightly`, then the extra steps the project declares), opens or comments on one GitHub issue while red, closes it when green again, writes one JSON line to `~/.local/state/kitchen/nightly/<project>.jsonl`, and sends a local notification on red or incomplete runs.

Schedule it with `bin/install-schedule <project> [hour]` (default `02:00` daily): launchd on macOS, systemd user timer on Linux (requires `loginctl enable-linger $USER`).

## What runs

The project decides, in its own repository, at the commit under test:

1. `bin/check nightly`, the project's nightly tier and the single source of truth for what a night checks. `bin/check --list` must name `nightly`; a project without an executable `bin/check` or without that tier is a `config` failure (`incomplete`), never green.
2. Then each step in `.kitchen/nightly-steps`, if the project commits one: one `name|command` per line, run in `bash -e -o pipefail` from the clone root; blank lines and `#` comments are skipped. Use it for proof scenarios too slow or too specific for `bin/check nightly` (another topology, another database pooler). Names use letters, digits, `.`, `_` and `-`, and are unique; `nightly` is taken.

```text
# .kitchen/nightly-steps
pgbouncer|VERIFY_PGBOUNCER=1 tools/verify prove
```

The first failure stops the run. The machine config below says where and how to run, never what: a config that still sets `GUARD_STEPS` is refused as a `config` failure until its steps move into the project.

## Machine config

One file per project at `~/.config/kitchen/automation/<project>.env`, outside this public repo:

```bash
REPO_URL="git@github.com:owner/repo.git"
GH_REPO="owner/repo"
BRANCH="dev"
EXTRA_PATH="$HOME/.dotnet"            # optional; tools launchd cannot find on its own
NEEDS_DOCKER=1                        # optional; 1 fails the run if Docker is unavailable
GUARD_LABEL="nightly-guard"           # optional; GitHub issue label (default: nightly-guard)
export VERIFY_PORT=5610               # optional; exported variables reach bin/check and every step (machine-specific ports)
CLEANUP_CMD="make stop"               # optional; runs after steps finish
STEP_TIMEOUT_SECONDS=3600             # optional; deadline per step (default: 3600)
LOCK_WAIT_SECONDS=3600                # optional; wait for an existing run before skipping as busy
GH_TIMEOUT_SECONDS=120                # optional; deadline for gh calls
NET_TIMEOUT_SECONDS=600               # optional; deadline for git clone/fetch
KITCHEN_NOTIFY="off"                  # optional; set to off on a headless timer user with no notification bus
```

## Nightly record

One JSON line per run in `~/.local/state/kitchen/nightly/<project>.jsonl`: `ts`, `started`, `sha`, `status` (`running`, `green`, `red`, `incomplete`), `failed_step`, `cleanup`, `steps` (`[{"name", "seconds", "status"}]`: `nightly` for `bin/check nightly`, then each extra step), `check_steps`, `warnings`, `run_id`, `log`.

- `check_steps` holds the steps `bin/check nightly` reported in its log, as `bin/check: <name> ok (12s)`, `bin/check: <name> FAILED (exit 1, 12s)`, `bin/check: <name> ok (reused ...)` or `bin/check: <name> skipped: ...`: `[{"name", "seconds", "status"}]` with status `green`, `red`, `reused` or `skipped` and `seconds` null when the line gives none. It is `[]` when `bin/check` printed no such line, `null` when its log could not be read, and absent when `bin/check nightly` did not run.
- A run without steps, with a malformed or duplicate step, without a `bin/check` nightly tier, or with `GUARD_STEPS` still in the machine config is `incomplete` (`failed_step: config`), never green.
- Trial runs (`GUARD_ONLY="nightly"` or `GUARD_ONLY="<extra-step>"`) run only the named steps and are neither recorded nor reported.
- `lib/supervise.py` holds a project lock, runs the job in its own process group, and stops leftover processes holding files in the clone (sparing processes older than the job).
- Log excerpts posted to GitHub issues and notifications are redacted with the same credential and denylist patterns as `kitchen retro`.
