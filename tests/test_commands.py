"""Tests for `kitchen retro` (Claude Code, Codex and Antigravity transcript extraction, provenance, and remote sources)."""
import json
import os
import unittest
from pathlib import Path

from tests.test_kitchen import KitchenFixture


class RetroTests(KitchenFixture):
    """Fixtures follow the real transcript formats: Claude Code project JSONL, Codex rollout JSONL, and Antigravity
    brain logs (compact transcript.jsonl, whose cut fields and JSON-encoded tool arguments are whole in transcript_full.jsonl)."""

    def setUp(self):
        super().setUp()
        self.fakebin = Path(self.tmp.name) / "fakebin"
        self.fakebin.mkdir()

    def fake(self, name, body):
        path = self.fakebin / name
        path.write_text(f"#!/usr/bin/env bash\n{body}\n")
        path.chmod(0o755)

    def claude_event(self, text, ts="2099-01-01T10:00:00Z", **extra):
        event = {"type": "user", "timestamp": ts, "cwd": "/work/shop", "entrypoint": "claude-desktop",
                 "promptSource": "sdk", "origin": {"kind": "human"}, "message": {"content": text}}
        event.update(extra)
        return event

    def write_claude(self, events, session="s1", folder="-work-shop"):
        path = self.home / ".claude" / "projects" / folder
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{session}.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))

    def write_codex(self, name, source, texts, **meta):
        folder = self.home / ".codex" / "sessions" / "2099" / "01" / "01"
        folder.mkdir(parents=True, exist_ok=True)
        payload = {"id": name, "cwd": "/work/api", "originator": "Codex Desktop", "source": source, "thread_source": "user", **meta}
        lines = [{"type": "session_meta", "timestamp": "2099-01-01T09:00:00Z", "payload": payload}]
        for entry in texts:
            text, client = (entry, True) if isinstance(entry, str) else entry
            item = {"type": "UserMessage", "id": f"u-{len(lines)}", "content": [{"type": "text", "text": text}]}
            if client:
                item["client_id"] = f"c-{len(lines)}"
            lines.append({"timestamp": "2099-01-01T10:00:00Z", "type": "event_msg", "payload": {"type": "item_completed", "thread_id": name, "item": item}})
        (folder / f"rollout-{name}.jsonl").write_text("".join(json.dumps(line, separators=(",", ":")) + "\n" for line in lines))

    T3_INSTRUCTIONS = "<t3_code_instructions>\n## T3 Code interaction mode: Default\nPrefer making reasonable assumptions.\n</t3_code_instructions>"

    def ag_envelope(self, request, wrapped=True):
        """The USER_INPUT content Antigravity records: T3 Code wraps a typed prompt with its instructions."""
        inner = f"{self.T3_INSTRUCTIONS}\n\n<user_request>\n{request}\n</user_request>\n<runtime_info>T3 Code.</runtime_info>" if wrapped else request
        return f"<USER_REQUEST>\n{inner}\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\nThe current local time is: now.\n</ADDITIONAL_METADATA>"

    def ag_input(self, step, content, ts="2099-01-01T10:00:00Z", **extra):
        return {"step_index": step, "source": "USER_EXPLICIT", "type": "USER_INPUT", "status": "DONE", "created_at": ts,
                "content": content, **extra}

    def write_antigravity(self, brain, session, steps, full=None):
        logs = brain / session / ".system_generated" / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        (logs / "transcript.jsonl").write_text("".join(json.dumps(e) + "\n" for e in steps))
        if full is not None:
            (logs / "transcript_full.jsonl").write_text("".join(json.dumps(e) + "\n" for e in full))

    def compact_args(self, args):
        """transcript.jsonl stores each tool argument JSON-encoded (measured with Antigravity in T3 Code)."""
        return {key: json.dumps(value, separators=(",", ":")) for key, value in args.items()}

    def retro(self, *args):
        return self.kitchen("retro", "--since", "1d", "--json", *args, cwd=self.home)

    def texts(self, *args):
        return [p["text"] for p in json.loads(self.retro(*args).stdout)]

    def test_claude_keeps_human_prompts_and_drops_injected_turns(self):
        self.write_claude([
            self.claude_event("no, eso está mal otra vez"),
            self.claude_event([{"type": "tool_result", "content": "output"}]),
            self.claude_event("<system-reminder>context</system-reminder>"),
            self.claude_event("Context handoff (manual_context): moved"),
            self.claude_event("Act as the research sub-agent for this task. Do X"),
            self.claude_event("old prompt", ts="2000-01-01T00:00:00Z"),
        ])
        self.assertEqual(self.texts("--tool", "claude"), ["no, eso está mal otra vez"])

    def test_claude_excludes_by_provenance_including_cli_and_t3_launches(self):
        launched = "Without using any tools, answer in one line: which language do you reply in?"
        brief = "This thread starts a discussion with the owner about the kitchen. Work in your worktree."
        self.write_claude([
            self.claude_event("dale, sigue"),
            self.claude_event("Background task finished", origin={"kind": "task-notification"}, promptSource="system"),
            self.claude_event("Run unattended.", entrypoint="sdk-cli", origin=None),
            self.claude_event("Delegated task node:delegated-task:abc reached a terminal state. Use task_status.", origin=None),
            self.claude_event("replayed prompt", uuid="u-replay"),
            {"type": "assistant", "uuid": "a-replay", "parentUuid": "u-replay", "requestId": "req_syn_0001", "message": {"content": []}},
        ])
        self.write_claude([
            {"type": "queue-operation", "operation": "enqueue", "timestamp": "2099-01-01T10:00:00Z", "content": launched},
            self.claude_event(launched, entrypoint="sdk-ts", origin=None, cwd="/tmp"),
        ], session="probe", folder="-tmp")
        self.write_claude([
            self.claude_event(brief, entrypoint="sdk-ts", origin=None, cwd="/wt/docs"),
            self.claude_event("listame los principios", entrypoint="sdk-ts", origin=None, cwd="/wt/docs", ts="2099-01-01T10:05:00Z"),
        ], session="child", folder="-wt-docs")
        self.write_claude([
            {"type": "assistant", "timestamp": "2099-01-01T09:59:00Z", "message": {"content": [
                {"type": "tool_use", "name": "Bash", "input": {"command": f"cd /tmp && claude -p '{launched}' --model x"}},
                {"type": "tool_use", "name": "mcp__t3-code__t3_thread_launch", "input": {"title": "Docs", "message": brief}},
            ]}},
        ], session="parent", folder="-work-lead")

        result = self.kitchen("retro", "--since", "1d", "--tool", "claude", cwd=self.home)
        self.assertEqual(self.texts("--tool", "claude"), ["dale, sigue", "listame los principios"])
        self.assertIn("2 prompts included · 6 excluded (notification 2, agent-launched 2, non-interactive 1, replayed 1)", result.stdout.splitlines()[-1])

    def test_heredoc_mentioning_claude_p_launches_nothing_and_unlinked_launch_is_unknown(self):
        brief = "This thread starts a discussion with the owner about the kitchen."
        self.write_claude([self.claude_event(brief, entrypoint="sdk-ts", origin=None, cwd="/wt/docs")], session="thread", folder="-wt-docs")
        heredoc = f"python3 - <<'EOF'\nLAUNCH = 'claude -p'\nBRIEF = '{brief}'\nEOF"
        self.write_claude([
            {"type": "assistant", "timestamp": "2099-01-01T10:20:00Z", "cwd": "/elsewhere", "message": {"content": [
                {"type": "tool_use", "name": "Bash", "input": {"command": heredoc}}]}},
        ], session="editor", folder="-elsewhere")
        self.assertEqual(self.texts("--tool", "claude"), [brief])

        launched = "Without using any tools, answer in one line: which language do you reply in?"
        self.write_claude([
            self.claude_event(launched, entrypoint="sdk-ts", origin=None, cwd="/tmp"),
            self.claude_event("y en inglés?", entrypoint="sdk-ts", origin=None, cwd="/tmp", ts="2099-01-01T10:03:00Z"),
        ], session="probe", folder="-tmp")
        self.write_claude([
            {"type": "assistant", "timestamp": "2099-01-01T08:00:00Z", "cwd": "/srv", "message": {"content": [
                {"type": "tool_use", "name": "Bash", "input": {"command": f"claude -p '{launched}'"}}]}},
        ], session="parent", folder="-srv")
        result = self.kitchen("retro", "--since", "1d", "--tool", "claude", cwd=self.home)
        self.assertIn("y en inglés?", self.texts("--tool", "claude"))
        self.assertIn("1 unknown provenance", result.stdout.splitlines()[-1])

    def test_t3_notices_compaction_artifacts_and_human_quoted_notice(self):
        typed = {"entrypoint": "sdk-ts", "origin": None, "promptSource": "sdk"}
        quoted = "Note: the T3 server restarted, and this background work was cancelled\nEso es falso."
        summary = "<artifact-content-authored-by-others/>\nThis session is being continued from a previous conversation."
        self.write_claude([
            self.claude_event("Update on pull request #62 (https://github.com/o/r/pull/62), which T3 Code is watching for you:\n- passed", **typed),
            self.claude_event("Note: the T3 server restarted, and this background work was cancelled before it finished.", **typed, ts="2099-01-01T10:01:00Z"),
            self.claude_event("Delegated tasks node:a, node:b reached terminal states.", **typed, ts="2099-01-01T10:01:10Z"),
            self.claude_event(summary, **typed, ts="2099-01-01T10:01:20Z"),
            self.claude_event(quoted, origin={"kind": "human"}, ts="2099-01-01T10:02:00Z"),
        ])
        self.assertEqual(self.texts("--tool", "claude"), [quoted])

    def test_codex_provenance_heartbeats_t3_sends_redaction_and_match(self):
        heartbeat = "<heartbeat>\n  <automation_id>phone-progress</automation_id>\n</heartbeat>"
        brief = "Lead update 2: read UPDATE-2.md and check the live model."
        self.write_codex("thread", "vscode", [
            "## Context:\nfiles\n## My request for Codex:\nsube a dev",
            (heartbeat, False),
            (brief, False),
            ("Delegated task node:delegated-task:abc reached a terminal state.", False),
            "use token=abc123 please",
        ])
        self.write_codex("probe", "exec", ["say hi"], originator="codex_exec")
        self.write_codex("child", "vscode", ["explore"], thread_source="subagent")
        self.write_claude([
            {"type": "assistant", "timestamp": "2099-01-01T09:59:50Z", "cwd": "/work/lead", "message": {"content": [
                {"type": "tool_use", "name": "mcp__t3-code__t3_thread_send", "input": {"threadId": "thread", "message": brief}}]}},
        ], session="lead", folder="-work-lead")

        self.assertEqual(self.texts("--tool", "codex"), ["sube a dev", "use [REDACTED] please"])
        self.assertEqual(self.texts("--tool", "codex", "--match", "sube"), ["sube a dev"])
        prompts = json.loads(self.retro("--tool", "codex", "--include-automated").stdout)
        self.assertTrue(any(p["excluded"] == "automation" for p in prompts))
        self.assertTrue(any(p["excluded"] == "agent-launched" for p in prompts))

    def test_multiple_claude_accounts_and_remote_ssh_sources(self):
        self.write_claude([self.claude_event("aquí", ts="2099-01-01T10:00:00Z")])
        second = self.home / ".claude-personal-2" / "projects" / "-work-api"
        second.mkdir(parents=True)
        (second / "s2.jsonl").write_text(json.dumps(self.claude_event("dos", ts="2099-01-01T10:30:00Z")) + "\n")

        (self.home / "config").mkdir(exist_ok=True)
        (self.home / "config" / "retro-sources.txt").write_text("ssh far-host ops\nssh dead-host\n")
        remote = [{"ts": "2099-01-01T09:00:00+00:00", "tool": "claude", "project": "/w/api", "session": "r1",
                   "text": "allá", "excluded": None, "source": "claude ~/.claude"}]
        body = (f'if [ "$5" = dead-host ] || [ "$7" = dead-host ]; then exit 255; fi\n'
                f"cat <<'EOF'\n{json.dumps(remote)}\nEOF\n"
                "echo '1 prompts included · 0 excluded (none) · 0 unknown provenance · sources: claude ~/.claude ok' >&2")
        self.fake("fake-ssh", f'printf "%s\\n" "$@" >> "{self.home}/ssh-args"\n{body}')

        result = self.kitchen("retro", "--since", "1d", "--json", cwd=self.home,
                              env_extra={"KITCHEN_SSH": str(self.fakebin / "fake-ssh")})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([p["text"] for p in json.loads(result.stdout)], ["allá", "aquí", "dos"])
        self.assertIn("ssh far-host ops ok [claude ~/.claude ok]", result.stderr)
        self.assertIn("ssh dead-host unreachable", result.stderr)

        home_only = self.kitchen("retro", "--since", "1d", "--home-only", cwd=self.home,
                                 env_extra={"KITCHEN_SSH": str(self.fakebin / "fake-ssh")})
        self.assertNotIn("far-host", home_only.stdout)

    def test_t3_scheduled_and_agent_sent_prefixes_in_claude_and_codex(self):
        sdk = {"entrypoint": "sdk-ts", "origin": None, "promptSource": "sdk"}
        scheduled = '[T3 Code: scheduled task "daily audit" sent this prompt, not the user typing in this chat.]\nRun the audit.'
        agent = '[T3 Code: the agent in T3 thread "lead" sent this message, not the user.]\nAct as the reviewer.'
        tools = "[T3 Code: this message came through T3 Code's tools from another session.]\nCheck PR 9."
        quoted = '[T3 Code: scheduled task "daily audit" sent this prompt, not the user typing in this chat.] por qué corrió dos veces?'
        self.write_claude([
            self.claude_event(scheduled, **sdk),
            self.claude_event(agent, **sdk, ts="2099-01-01T10:01:00Z"),
            self.claude_event(tools, **sdk, ts="2099-01-01T10:02:00Z"),
            self.claude_event(quoted, ts="2099-01-01T10:03:00Z"),  # origin kind human: the owner pasted it
            self.claude_event(agent + " typed", **{**sdk, "promptSource": "typed"}, ts="2099-01-01T10:04:00Z"),
        ])
        result = self.kitchen("retro", "--since", "1d", "--tool", "claude", cwd=self.home)
        self.assertEqual(self.texts("--tool", "claude"), [quoted, agent + " typed"])
        self.assertIn("2 prompts included · 3 excluded (automation 1, agent-launched 2)", result.stdout.splitlines()[-1])

        self.write_codex("thread", "vscode", [(scheduled, False), (agent, False), (tools, False), quoted, agent])
        prompts = json.loads(self.retro("--tool", "codex", "--include-automated").stdout)
        self.assertEqual([(p["text"], p["excluded"]) for p in prompts],
                         [(scheduled, "automation"), (agent, "agent-launched"), (tools, "agent-launched"), (quoted, None), (agent, None)])

        # Leading T3 banners must be classified BEFORE `## My request for Codex:` extraction strips them.
        wrapped_sched = f"{scheduled}\n## Context:\nfiles\n## My request for Codex:\nrun checks"
        wrapped_agent = f"{agent}\n## Context:\nfiles\n## My request for Codex:\nreview diff"
        self.write_codex("wrapped", "vscode", [(wrapped_sched, False), (wrapped_agent, False)])
        wrapped = [p for p in json.loads(self.retro("--tool", "codex", "--include-automated").stdout) if p["session"] == "wrapped"]
        self.assertEqual([(p["text"], p["excluded"]) for p in wrapped],
                         [("run checks", "automation"), ("review diff", "agent-launched")])

    def test_antigravity_sources_tool_filter_provenance_and_redaction(self):
        cli = self.home / ".gemini" / "antigravity-cli" / "brain"
        acp = self.home / ".t3" / "userdata" / "providers" / "antigravity" / "f00d" / "antigravity-acp" / "brain"
        self.write_antigravity(cli, "cli-1", [
            self.ag_input(0, self.ag_envelope("Reply with just: ok", wrapped=False)),
            {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "created_at": "2099-01-01T10:00:01Z", "tool_calls": []},
            self.ag_input(2, self.ag_envelope("old prompt", wrapped=False), ts="2000-01-01T00:00:00Z"),
        ])
        self.write_antigravity(acp, "acp-1", [
            self.ag_input(0, self.ag_envelope("no, eso está mal otra vez y usa token=abc123"), ts="2099-01-01T10:01:00Z"),
            self.ag_input(1, self.ag_envelope('[T3 Code: scheduled task "audit" sent this prompt, not the user typing in this chat.]\nGo')),
            self.ag_input(2, self.ag_envelope('[T3 Code: the agent in T3 thread "lead" sent this message, not the user.]\nHi')),
            self.ag_input(3, self.ag_envelope("Update on pull request #7 (https://github.com/o/r/pull/7), which T3 Code is watching for you:\n- ok", wrapped=False)),
            self.ag_input(4, self.ag_envelope("Act as the research sub-agent for this task. Look")),
            self.ag_input(5, self.ag_envelope("<system-reminder>context</system-reminder>")),
            {"step_index": 6, "source": "SYSTEM", "type": "SYSTEM_MESSAGE", "created_at": "2099-01-01T10:02:00Z", "content": "USER_INPUT echo"},
        ])
        elsewhere = self.home / "old-host" / "antigravity"
        self.write_antigravity(elsewhere / "brain", "old-1", [self.ag_input(0, self.ag_envelope("desde la copia"), ts="2099-01-01T10:03:00Z")])
        (self.home / "config").mkdir(exist_ok=True)
        (self.home / "config" / "retro-sources.txt").write_text(f"{elsewhere}\n{cli}\n")
        self.write_claude([self.claude_event("aquí en claude", ts="2099-01-01T09:00:00Z")])

        mine = ["Reply with just: ok", "no, eso está mal otra vez y usa [REDACTED]", "desde la copia"]
        self.assertEqual(self.texts("--tool", "antigravity"), mine)
        self.assertEqual(self.texts(), ["aquí en claude", *mine])
        self.assertEqual(self.texts("--tool", "codex"), [])
        result = self.kitchen("retro", "--since", "1d", "--tool", "antigravity", cwd=self.home)
        last = result.stdout.splitlines()[-1]
        self.assertIn("3 prompts included · 5 excluded (notification 1, harness 1, subagent 1, automation 1, agent-launched 1)", last)
        self.assertIn("antigravity ~/.gemini/antigravity-cli/brain ok", last)
        self.assertIn("antigravity ~/.t3/userdata/providers/antigravity/f00d/antigravity-acp/brain ok", last)
        self.assertIn("antigravity ~/old-host/antigravity/brain ok", last)
        self.assertEqual(last.count("antigravity-cli"), 1)  # listed again in retro-sources.txt, read once
        self.assertIn("2099-01-01T10:00  antigravity ?", result.stdout)
        self.assertNotIn("t3_code_instructions", result.stdout)

    def test_antigravity_cut_prompt_comes_whole_from_the_full_log_or_is_unknown(self):
        brain = self.home / ".gemini" / "antigravity-cli" / "brain"
        prompt = "Mira, te voy a describir mi flujo ideal: " + "paso. " * 40 + "y al final me dices qué opinas"
        whole = self.ag_envelope(prompt)
        cut = whole[:60] + "\n<truncated 900 bytes>\n" + whole[-120:]  # the compact log keeps the head and the tail
        self.assertNotIn("<user_request>", cut)
        steps = [self.ag_input(4, cut, truncated_fields=["content"])]
        # the full log is matched by step_index, not by line: an extra first line shifts every line number
        full = [{"step_index": 0, "type": "CHECKPOINT"}, self.ag_input(4, whole)]
        self.write_antigravity(brain, "s-full", steps, full=full)
        self.assertEqual(self.texts("--tool", "antigravity", "--full"), [prompt])

        self.write_antigravity(brain, "s-lost", [
            self.ag_input(0, cut, truncated_fields=["content"], ts="2099-01-01T10:01:00Z"),
            self.ag_input(1, self.ag_envelope("dale con " + "x" * 30 + "\n<truncated 50 bytes>\n y sigue"), truncated_fields=["content"],
                          ts="2099-01-01T10:02:00Z"),
            self.ag_input(2, self.ag_envelope("intacto").replace("Prefer making", "Prefer\n<truncated 9 bytes>\nmaking"),
                          truncated_fields=["content"], ts="2099-01-01T10:03:00Z"),
        ])
        result = self.kitchen("retro", "--since", "1d", "--tool", "antigravity", "--include-automated", "--json", "--full", cwd=self.home)
        prompts = [p for p in json.loads(result.stdout) if p["session"] == "s-lost"]
        self.assertEqual([p["excluded"] for p in prompts], ["unknown", "unknown", None])
        self.assertEqual(prompts[0]["text"], "[prompt cut in transcript.jsonl and not in transcript_full.jsonl]")
        self.assertEqual(prompts[2]["text"], "intacto")  # the cut fell in T3's instructions: the prompt is whole
        self.assertNotIn("T3 Code interaction mode", result.stdout)
        self.assertIn("2 prompts included · 0 excluded (none) · 2 unknown provenance", result.stderr)

    def test_antigravity_orchestrator_launches_mark_the_messages_it_sent(self):
        brief = "Review PR 9 for the retro filter and report findings only."
        task = "Goal: implement the retro filter in your worktree and commit."
        probe = "Without using any tools, answer in one line: which language do you reply in?"
        brain = self.home / ".t3" / "userdata" / "providers" / "antigravity" / "beef" / "antigravity-acp" / "brain"
        send = {"name": "mcp_t3-code_tool_call", "args": self.compact_args(
            {"name": "t3_thread_send", "arguments": {"threadId": "thread", "message": brief}, "toolSummary": "Send"})}
        bash = {"name": "run_command", "args": self.compact_args({"CommandLine": f"cd /tmp && claude -p '{probe}'", "toolSummary": "Probe"})}
        delegate = {"name": "mcp_t3-code_delegate_task", "args": {"task": task, "mode": "async", "title": "Worker"}}
        self.write_antigravity(brain, "lead", [
            {"step_index": 0, "source": "MODEL", "type": "PLANNER_RESPONSE", "created_at": "2099-01-01T09:59:50Z", "tool_calls": [send, bash]},
            {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "created_at": "2099-01-01T09:59:55Z",
             # The launch tool name itself is cut out of the compact line; recovery must still inspect transcript_full.jsonl.
             "tool_calls": [{"name": "read_file", "args": {"Path": '"<truncated 900 bytes>"'}}],
             "truncated_fields": ["tool_calls"]},
        ], full=[{"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "created_at": "2099-01-01T09:59:55Z", "tool_calls": [delegate]}])
        self.write_codex("thread", "vscode", [(brief, False), "y esto lo escribí yo"])
        # Same brief sent to another thread must NOT be excluded by a t3_thread_send targeting "thread".
        self.write_codex("other-thread", "vscode", [(brief, False)])
        sdk = {"entrypoint": "sdk-ts", "origin": None, "promptSource": "sdk"}
        self.write_claude([self.claude_event(task, **sdk, cwd="/wt/x")], session="worker", folder="-wt-x")
        self.write_claude([self.claude_event(probe, **sdk, cwd="/tmp")], session="probe", folder="-tmp")
        self.assertEqual(self.texts(), [brief, "y esto lo escribí yo"])
        result = self.kitchen("retro", "--since", "1d", cwd=self.home)
        self.assertIn("2 prompts included · 3 excluded (agent-launched 3)", result.stdout.splitlines()[-1])

    def test_antigravity_preserves_xml_tight_banners_ambiguous_full_relative_cwd_and_symlinks(self):
        cli = self.home / ".gemini" / "antigravity-cli" / "brain"
        xml_cli = "Please parse <user_request>example</user_request> cleanly"
        xml_t3 = "Keep <t3_code_instructions>literal</t3_code_instructions> and <runtime_info>sample</runtime_info> intact"
        not_banner = "[T3 Code: scheduled task setup] cómo lo configuro?"
        self.write_antigravity(cli, "xml-1", [
            self.ag_input(0, self.ag_envelope(xml_cli, wrapped=False)),
            self.ag_input(1, self.ag_envelope(xml_t3), ts="2099-01-01T10:01:00Z"),
            self.ag_input(2, self.ag_envelope(not_banner), ts="2099-01-01T10:02:00Z"),
        ])

        # Ambiguous duplicate step_index, mismatched created_at, and missing created_at in full log must stay unknown.
        cut = self.ag_envelope("ignored")[:50] + "\n<truncated 800 bytes>\n" + self.ag_envelope("ignored")[-60:]
        self.write_antigravity(cli, "ambig", [
            self.ag_input(4, cut, truncated_fields=["content"], ts="2099-01-01T10:03:00Z"),
            self.ag_input(5, cut, truncated_fields=["content"], ts="2099-01-01T10:04:00Z"),
            self.ag_input(6, cut, truncated_fields=["content"], ts="2099-01-01T10:05:00Z"),
        ], full=[
            self.ag_input(4, self.ag_envelope("wrong one"), ts="2099-01-01T10:03:00Z"),
            self.ag_input(4, self.ag_envelope("wrong two"), ts="2099-01-01T10:03:00Z"),
            self.ag_input(5, self.ag_envelope("wrong timestamp"), ts="2099-01-01T11:59:00Z"),
            {"step_index": 6, "source": "USER_EXPLICIT", "type": "USER_INPUT", "content": self.ag_envelope("missing ts")},
        ])

        # Symlinked session directory across a second Antigravity root is counted once with its resolved session id.
        mirror = self.home / "mirror-ag" / "brain"
        mirror.mkdir(parents=True)
        (mirror / "xml-1-link").symlink_to(cli / "xml-1")
        (self.home / "config").mkdir(exist_ok=True)
        (self.home / "config" / "retro-sources.txt").write_text(f"{mirror}\n")

        # Relative Cwd in run_command must never resolve against kitchen retro's own cwd, and a t3_thread_send that lost
        # its destination threadId must not match prompts in other sessions.
        rel_probe = "Relative cwd prompt that should not link to retro cwd"
        lost_dest = "Message from a cut send whose threadId was lost"
        sub = self.home / "relsub"
        sub.mkdir()
        self.write_antigravity(cli, "rel-lead", [{
            "step_index": 0, "source": "MODEL", "type": "PLANNER_RESPONSE", "created_at": "2099-01-01T09:59:50Z",
            "tool_calls": [
                {"name": "run_command", "args": self.compact_args({"CommandLine": f"claude -p '{rel_probe}'", "Cwd": "relsub"})},
                {"name": "mcp_t3-code_t3_thread_send", "args": self.compact_args({"message": lost_dest})},
            ],
        }])
        sdk = {"entrypoint": "sdk-ts", "origin": None, "promptSource": "sdk"}
        self.write_claude([self.claude_event(rel_probe, **sdk, cwd=str(sub))], session="rel-child", folder="-relsub")
        self.write_codex("bystander", "vscode", [(lost_dest, False)])

        ag_all = json.loads(self.retro("--tool", "antigravity", "--include-automated").stdout)
        self.assertEqual([p["text"] for p in ag_all if p["excluded"] is None], [xml_cli, xml_t3, not_banner])
        self.assertEqual({p["session"] for p in ag_all if p["excluded"] is None}, {"xml-1"})
        ambig = [p for p in ag_all if p["session"] == "ambig"]
        self.assertEqual([p["excluded"] for p in ambig], ["unknown", "unknown", "unknown"])
        rel = json.loads(self.retro("--tool", "claude", "--include-automated").stdout)
        self.assertEqual([p["excluded"] for p in rel], ["unknown"], "relative Cwd cannot prove linked launch")
        self.assertEqual(self.texts("--tool", "codex"), [lost_dest], "t3_thread_send without threadId must not exclude another session")

    def test_antigravity_malformed_lines_and_unreadable_sources_report_truthful_coverage(self):
        cli = self.home / ".gemini" / "antigravity-cli" / "brain"
        log = cli / "bad-json" / ".system_generated" / "logs" / "transcript.jsonl"
        log.parent.mkdir(parents=True)
        log.write_text(
            json.dumps(self.ag_input(0, self.ag_envelope("bueno", wrapped=False))) + "\n"
            + '{"step_index": 1, "type": "USER_INPUT", broken\n'
            + '{"step_index": 3,}\n'
            + json.dumps({"step_index": 2, "source": "USER_EXPLICIT", "type": "USER_INPUT",
                          "created_at": 1700000000, "content": self.ag_envelope("numeric ts", wrapped=False)}) + "\n"
        )
        res = self.kitchen("retro", "--since", "1d", "--tool", "antigravity", cwd=self.home)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.texts("--tool", "antigravity"), ["bueno"])
        self.assertIn("partial (3 malformed)", res.stdout.splitlines()[-1])

        if os.geteuid() == 0:
            return
        self.write_claude([self.claude_event("claude sigue vivo")])
        locked_log = cli / "locked-s" / ".system_generated" / "logs" / "transcript.jsonl"
        locked_log.parent.mkdir(parents=True)
        locked_log.write_text(json.dumps(self.ag_input(0, self.ag_envelope("secreto", wrapped=False))) + "\n")
        locked_log.chmod(0o000)
        self.addCleanup(lambda: locked_log.chmod(0o644) if locked_log.exists() else None)
        claude_res = self.kitchen("retro", "--since", "1d", "--tool", "claude", cwd=self.home)
        self.assertEqual(claude_res.returncode, 0, claude_res.stderr)
        self.assertEqual(self.texts("--tool", "claude"), ["claude sigue vivo"])
        self.assertIn("unknown (launch scan:", claude_res.stdout.splitlines()[-1])

        locked_brain = self.home / ".gemini" / "antigravity-locked" / "brain"
        locked_brain.mkdir(parents=True)
        locked_brain.chmod(0o000)
        self.addCleanup(lambda: locked_brain.chmod(0o755) if locked_brain.exists() else None)
        ag_res = self.kitchen("retro", "--since", "1d", "--tool", "antigravity", cwd=self.home)
        self.assertEqual(ag_res.returncode, 0, ag_res.stderr)
        self.assertIn("antigravity ~/.gemini/antigravity-locked/brain unknown (Permission denied)", ag_res.stdout.splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
