# guards

- **Reached by:** `kitchen guards [repo] [--check]`
- **Observable result:** copies `kitchen-guard` and `chef-mode-after-compact` into `.kitchen/hooks/` (or references `hooks/` directly in this repo), writes one PreToolUse handler (with POSIX-sh prefilter) and one SessionStart compact handler with the 13 group actions to `.claude/settings.json` and `.codex/hooks.json`, removes legacy vendored files, and `--check` fails on drift
- **Proved by:** tests/test_guards.py (GuardsTests), tests/test_hooks.py
- **Resume after compaction.** Run the script directly for both provider environments with a synthetic session and transcript. The reminder matches the output for an empty payload. See `test_compaction_reminder_names_recovery_steps_without_echoing_session_data`. The installed handlers are exercised separately in `tests/test_guards.py`. These checks cover the reminder and wiring only.
