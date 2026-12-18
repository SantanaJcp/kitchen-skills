# Agent hooks

Two scripts, installed per project with `kitchen guards <repo>` (into `.kitchen/hooks/`, wired from `.claude/settings.json` and `.codex/hooks.json`; in this repo, those settings call `hooks/` directly).

- `kitchen-guard` (`PreToolUse` on `Bash`): one process per shell call, fronted by a POSIX-sh prefilter that exits 0 without starting Python when the call mentions none of `git`, `rm`, or `gh`. Blocks with exit 2 and an actionable message on stderr:
  1. `git commit --no-verify` / `-n`, `--no-verify` on hooked git commands, and `core.hooksPath` overrides;
  2. recursive `rm` outside temp/scratch dirs (including per-user agent CLI scratch dirs such as `claude-<uid>` under temp/cache roots);
  3. `git push` to `dev`, `main`, `master`, or a pattern in `~/.config/kitchen/shared-branches.txt`;
  4. private-terms denylist matches in text published (`git commit`, `gh pr/issue`) from a kitchen checkout;
  5. git commands that discard uncommitted work for good: `git reset --hard`, `git clean -f` (or with `clean.requireForce=false`; `-n` is fine), `git checkout` of paths (`-- <paths>`, `.`, a worktree path) or `-f`, `git switch -f`/`--discard-changes`, `git restore` that touches the worktree (`--staged` alone is fine), and `git stash drop`/`clear`;
  6. AI attribution in text published by `git commit` or `gh pr/issue create|edit|comment|review|merge` (arguments, heredocs, `--body-file`/`-F` files and stdin): a `Co-Authored-By:` trailer naming an AI, or a "Generated with [Claude Code]" / "🤖 Generated with" line. Opt-in per project: it applies only in a repo that commits `.kitchen/no-ai-attribution` (any content; a comment saying why helps). The kitchen sets no global attribution rule, so a project that forbids attribution in its AGENTS.md or `commit-msg` hook commits the marker to stop it before it reaches GitHub.
  Fails closed (exit 2) on unreadable input or an unparseable command mentioning `git`, `rm`, or `gh`.
- `chef-mode-after-compact` (`SessionStart` on `compact`): prints the 13 group actions even without a local Kitchen installation. It asks an agent already in chef mode to re-read `chef-mode/SKILL.md` for all 37 actions. It never parses the transcript or grants authority. `tests/test_hooks.py` checks the reminder against the index.

Attack corpus and known limits (`eval`, nested `$(...)`, `xargs`, `find -exec`, ANSI-C escapes, git aliases, scripts in files, piped shells, `checkout-index`/`read-tree` plumbing, `gh api`): `tests/corpus/hooks/cases.json`.

Try it by hand:

```bash
echo '{"tool_name":"Bash","cwd":"/srv","tool_input":{"command":"git push origin dev"}}' | hooks/kitchen-guard; echo "exit $?"
```
