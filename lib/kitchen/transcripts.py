"""`kitchen retro`: my own prompts from Claude Code, Codex and Antigravity transcripts, for the retro skill to read.
Principles: `encode-lessons` (find the repeated corrections), `truthful-state` (a count built on automated messages is fake).

A retro counts interventions, so every message is classified by provenance first: who or what typed it.
Signals come from the transcript formats themselves, not from guessing at wording:
  Claude  origin.kind / promptSource (notifications), entrypoint sdk-cli (`claude -p`), assistant
          turns with a synthetic requestId (replayed history), and sessions whose first prompt an agent
          launched through `claude -p` or a T3 Code launch tool (found in that agent's own tool calls).
  Codex   session_meta originator/source/thread_source (exec, subagents, guardian reviews), user items
          without a client_id that carry the <heartbeat> envelope of a Codex automation, and messages a
          Claude agent sent into the thread through a T3 Code tool (found in that agent's own tool calls).
  Antigravity  USER_INPUT steps from USER_EXPLICIT, unwrapped from the <USER_REQUEST>/<user_request> envelope; a step
          the compact log cut is read whole from transcript_full.jsonl, and one that cannot be is unknown.
Agents that launch or message sessions are found in Claude and Antigravity tool calls alike.
A few envelopes have no structured marker (harness injections, T3 Code notices, and the `[T3 Code: ...]` line
T3 puts before a scheduled task's prompt or a message another agent sent); those are matched by their fixed
machine-written prefix, and only where the transcript does not mark the turn as typed by a human.

Sources: every Claude config dir in HOME (one per account: ~/.claude, ~/.claude-<name>), ~/.codex, every Antigravity
brain dir (~/.gemini/antigravity*/brain and each T3 Code Antigravity profile's), and the lines of
~/.config/kitchen/retro-sources.txt: a local path, or `ssh <host> [user]`. A remote source runs `kitchen retro` on its
own host, so it classifies where its transcripts live and only the prompts cross. A source that cannot be read is in
the coverage line as unreachable or unknown, never left out.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import shlex
import subprocess
import sys
from collections import Counter
from pathlib import Path

import importlib.util

from .common import config_dir, home, parse_since, parse_ts, private_terms
from .credentials import redact

T3_CONTEXT = re.compile(r"<t3_context.*?</t3_context>", re.S)
HARNESS = (
    "<task-notification", "<local-command", "<system-reminder",
    "This session is being continued", "[Request interrupted",
    "Context handoff (",  # T3 Code injects these when it moves context between threads
    "<artifact-content-authored-by-others/>",  # leads a compaction summary that restates artifacts others wrote
)
DELEGATED = re.compile(r"^Act as the [\w -]+ sub-agent for this task\.")  # T3 Code wraps delegated tasks this way
# T3 Code's own notices: a delegated task's state or result (its machine id leads), a watched pull request's update,
# background work a server restart cancelled
T3_NOTICE = re.compile(r"^(?:Delegated tasks? \S.*? reached (?:a )?terminal states?\."
                       r"|Delegated task node:delegated-task:\S+ "
                       r"|Update on pull request #\d+ \(\S+\), which T3 Code is watching for you:"
                       r"|Note: the T3 server restarted, and this background work was cancelled)")
# the line T3 Code puts before a prompt it sends for a scheduled task, or for an agent in another thread or session
T3_SCHEDULED = re.compile(r'^\[T3 Code: scheduled task "[^"\]]+" sent this prompt, not the user typing in this chat\.\]')
T3_AGENT_MSG = re.compile(
    r'^\[T3 Code: (?:the agent in T3 thread "[^"\]]+" sent this message, not the user\.'
    r"|this message came through T3 Code's tools[^\]]*\.)\]"
)
CODEX_REQUEST = re.compile(r"## My request(?: for Codex)?:\s*\n(.*)", re.S)
SLASH_COMMAND = re.compile(r"^<command-(?:name|message)>")  # Claude Code's envelope for a slash command I typed
COMMAND_NAME = re.compile(r"<command-name>([^<]*)</command-name>")
COMMAND_ARGS = re.compile(r"<command-args>([^<]*)</command-args>")
HEARTBEAT = re.compile(r"^<heartbeat>\s*<automation_id>([^<]+)</automation_id>")
LAUNCH = re.compile(r"\bclaude\b[^\n|;&]*\s(?:-p|--print)\b|\bcodex\s+exec\b")
# T3 Code tools that start a session with a prompt an agent wrote: the new thread's first message looks typed
# (promptSource "sdk", entrypoint "sdk-ts", no origin), exactly like a prompt the owner typed in T3.
T3_LAUNCH = re.compile(r'"name":\s*"mcp__t3[-_]code__(?:t3_thread_launch|create_threads|delegate_task|t3_thread_send)"')
T3_TEXT_KEYS = ("message", "task", "prompt")
CODEX_NOT_HUMAN_THREADS = {"subagent", "guardian_review", "security_scan"}
# Antigravity: transcript.jsonl is the compact log (long fields cut in the middle, tool arguments JSON-encoded);
# transcript_full.jsonl next to it has every step whole
AG_TRANSCRIPT = ".system_generated/logs/transcript.jsonl"
AG_ENVELOPE = re.compile(
    r"^\s*<USER_REQUEST>(.*)</USER_REQUEST>(?:\s*<(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>.*)?\s*$",
    re.S,
)
AG_LEADING_T3 = re.compile(r"^\s*<t3_code_instructions>.*?</t3_code_instructions>\s*", re.S)
AG_TRAILING_RUNTIME = re.compile(r"\s*<runtime_info>(?:(?!</?runtime_info>).)*</runtime_info>\s*$", re.S)
AG_REQUEST = re.compile(r"^\s*<user_request>(.*)</user_request>\s*$", re.S)
AG_CUT = re.compile(r"<truncated \d+ bytes>")
AG_CUT_TEXT = "[prompt cut in transcript.jsonl and not in transcript_full.jsonl]"
AG_T3_TOOL = re.compile(r"^mcp_t3[-_]code_(t3_thread_launch|create_threads|delegate_task|t3_thread_send|tool_call)$")
AG_LAUNCH_LINE = re.compile(r"mcp_t3[-_]code_(?:tool_call|delegate_task|t3_thread_launch|create_threads|t3_thread_send)")
T3_LAUNCH_TOOLS = {"t3_thread_launch", "create_threads", "delegate_task", "t3_thread_send"}
_AMBIGUOUS = object()

# Reasons a message is not counted as mine. Order is the order of the coverage line.
REASONS = ("notification", "harness", "subagent", "automation", "agent-launched", "non-interactive", "replayed")
UNKNOWN = "unknown"  # not counted as mine nor as excluded: the evidence is missing
SSH_TIMEOUT = 300  # seconds for a remote source's whole run
REMOTE_SOURCES = re.compile(r" · sources: (.*)$")


def scrub(text: str, terms: list | None = None) -> str:
    """Credentials out, then the private terms: <terms> (patterns) when given, else the denylist's (when there is one)."""
    text = redact(text)
    for pattern in (private_terms() or []) if terms is None else terms:
        text = pattern.sub("[PRIVATE]", text)
    return text


def prefix_key(text: str) -> str:
    return " ".join(text.split())[:60]


def _text_of(content) -> list[str]:
    if isinstance(content, list):
        return [part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text"]
    return [content or ""]


def prompt_text(raw: str) -> str:
    text = T3_CONTEXT.sub("", raw).strip()
    return slash_command(text) if SLASH_COMMAND.match(text) else text


def slash_command(text: str) -> str:
    """`<command-name>/reload-skills</command-name>...` becomes `/reload-skills`, with its arguments."""
    name, args = COMMAND_NAME.search(text), COMMAND_ARGS.search(text)
    return f"{name.group(1) if name else ''} {args.group(1) if args else ''}".strip() or text


LAUNCH_WINDOW = datetime.timedelta(minutes=10)  # a launched session starts right after its launch
_GUARD = None


def _guard():
    """The guard's shlex-based command splitter (hooks/kitchen-guard): which commands a Bash call actually runs."""
    global _GUARD
    if _GUARD is None:
        import importlib.machinery
        path = Path(__file__).resolve().parents[2] / "hooks" / "kitchen-guard"
        loader = importlib.machinery.SourceFileLoader("kitchen_guard", str(path))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        sys.modules[loader.name] = module
        loader.exec_module(module)
        _GUARD = module
    return _GUARD


def launched(command: str, cwd: str | None) -> list[dict]:
    """The `claude -p` / `codex exec` calls a Bash command really runs, with the directory each runs in. A command
    that only mentions one (a heredoc, an echo, a string in a script) launches nothing. A command the parser cannot
    read is kept as one launch of unknown directory, so it can only make a session `unknown`, never `agent-launched`."""
    guard = _guard()
    base_cwd = cwd if isinstance(cwd, str) and os.path.isabs(cwd) else None
    try:
        calls = guard.split_commands(command, base_cwd)
    except (guard.SplitError, RecursionError, ValueError):
        return [{"command": command, "dir": None}]
    out = []
    for call in calls:
        argv = call.argv
        if (call.name == "claude" and any(a in ("-p", "--print") for a in argv[1:])) or (call.name == "codex" and argv[1:2] == ["exec"]):
            # each argument quoted, so a short prompt still matches only as a whole argument (see matches_launch)
            quoted = " ".join('"' + " ".join(a.split()) + '"' for a in argv)
            resolved = os.path.realpath(call.cwd) if call.cwd and os.path.isabs(call.cwd) else None
            out.append({"command": quoted, "dir": resolved})
    return out


def _t3_target(tool_name: str, inp) -> str | None:
    """For t3_thread_send, carry the destination threadId so correlation does not bleed across sessions."""
    if tool_name.endswith("t3_thread_send") and isinstance(inp, dict):
        tid = inp.get("threadId")
        if isinstance(tid, str) and tid:
            return tid
    return None


def agent_launches(since, claude_roots: list[Path], antigravity_roots: list[Path] = ()) -> tuple[list[dict], list[dict]]:
    """`claude -p` / `codex exec` commands agents ran, in any account, and the prompts they sent through T3 Code tools:
    the command or text, the directory it ran in, and when. Also returns any per-root scan errors for source coverage."""
    launches, scan_errors = [], []
    for root in antigravity_roots:
        found, error = antigravity_launches(root, since)
        launches += found
        if error:
            scan_errors.append({"kind": "antigravity", "path": root, "error": error})
    for root in claude_roots:
        try:
            transcripts = sorted((root / "projects").glob("*/*.jsonl"))
        except OSError as error:
            scan_errors.append({"kind": "claude", "path": root, "error": error.strerror or str(error)})
            continue
        root_err = None
        for transcript in transcripts:
            try:
                if transcript.stat().st_mtime < since.timestamp():
                    continue
                with transcript.open(encoding="utf-8", errors="replace") as handle:
                    for line in handle:
                        if '"tool_use"' not in line or not (LAUNCH.search(line) or T3_LAUNCH.search(line)):
                            continue
                        try:
                            event = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        for part in event.get("message", {}).get("content", []) if event.get("type") == "assistant" else []:
                            if not (isinstance(part, dict) and part.get("type") == "tool_use"):
                                continue
                            raw_ts = event.get("timestamp")
                            ts = parse_ts(raw_ts) if isinstance(raw_ts, str) else None
                            tool_name = str(part.get("name") or "")
                            if T3_LAUNCH.search(json.dumps({"name": tool_name}, separators=(",", ":"))):
                                # the new thread's directory is chosen by T3 (often a fresh worktree), so it cannot be matched
                                target = _t3_target(tool_name, part.get("input"))
                                if tool_name.endswith("t3_thread_send") and target is None:
                                    continue  # without a usable destination threadId, never match across other sessions
                                for text in t3_texts(part.get("input")):
                                    launches.append({"command": " ".join(text.split()), "dir": None, "ts": ts,
                                                     "any_dir": True, "target_session": target})
                                continue
                            command = str((part.get("input") or {}).get("command", ""))
                            if LAUNCH.search(command):
                                launches += [{**found, "ts": ts} for found in launched(command, event.get("cwd"))]
            except OSError as error:
                root_err = root_err or (error.strerror or str(error))
        if root_err:
            scan_errors.append({"kind": "claude", "path": root, "error": root_err})
    return launches, scan_errors


def t3_texts(value) -> list[str]:
    """Every prompt in a T3 launch tool's input: `message`, `task` or `prompt`, at any depth (create_threads sends several)."""
    if isinstance(value, dict):
        found = [v for k, v in value.items() if k in T3_TEXT_KEYS and isinstance(v, str)]
        return found + [t for k, v in value.items() if k not in T3_TEXT_KEYS for t in t3_texts(v)]
    if isinstance(value, list):
        return [t for v in value for t in t3_texts(v)]
    return []


def matches_launch(prompt: str | None, command: str) -> bool:
    key = prefix_key(prompt or "")
    if not key:
        return False
    if len(key) >= 20:
        return key in command
    return f'"{key}"' in command or f"'{key}'" in command  # short prompts must appear quoted


def launch_evidence(first_prompt: str | None, cwd: str | None, started, launches: list[dict]) -> str | None:
    """"linked" when an agent launched this session: same text, run in this session's directory, just before it
    started. "unlinked" when only the text matches (another directory, another time): not enough to decide."""
    candidates = [launch for launch in launches if not launch.get("any_dir") and matches_launch(first_prompt, launch["command"])]
    if not candidates:
        return None
    here = os.path.realpath(cwd) if cwd else None
    for launch in candidates:
        if here and launch["dir"] == here and launch["ts"] and started and launch["ts"] <= started <= launch["ts"] + LAUNCH_WINDOW:
            return "linked"
    return "unlinked"


def t3_sent(text: str, ts, launches: list[dict], session: str | None = None) -> bool:
    """An agent sent this very message through a T3 tool just before it arrived. Per message, not per session:
    the owner keeps typing in a thread an agent opened, and those messages carry the same fields. T3 delivers the
    text as sent, so it must start the same way, not merely contain a piece of what the agent sent elsewhere.
    When the launch names a destination threadId (t3_thread_send), only that session matches."""
    key = prefix_key(text)
    if not key:
        return False
    for launch in launches:
        if not (launch.get("any_dir") and launch["ts"] and ts and launch["ts"] <= ts <= launch["ts"] + LAUNCH_WINDOW):
            continue
        if prefix_key(launch["command"]) != key:
            continue
        target = launch.get("target_session")
        if target is not None and session != target:
            continue
        return True
    return False


def scan_antigravity(root: Path) -> tuple[list[Path], int]:
    """Return (transcripts, unreadable_count) under an Antigravity brain dir, or a dir that holds `brain/`.
    Uses os.scandir and explicit os.stat so unreadable dirs raise OSError or count as unreadable instead of empty."""
    scan_dir = root / "brain" if root.name != "brain" and (root / "brain").is_dir() else root
    found, unreadable = [], 0
    with os.scandir(scan_dir) as entries:
        for entry in entries:
            try:
                if not entry.is_dir():
                    continue
                candidate = Path(entry.path) / AG_TRANSCRIPT
                if os.path.isfile(candidate):
                    found.append(candidate)
                else:
                    try:
                        os.stat(candidate)
                    except (FileNotFoundError, NotADirectoryError):
                        pass
                    except OSError:
                        unreadable += 1
            except OSError:
                unreadable += 1
    return sorted(found), unreadable


def antigravity_transcripts(root: Path) -> list[Path]:
    """The compact log of each session in an Antigravity brain dir, or in the dir that holds `brain/`."""
    found, _ = scan_antigravity(root)
    return found


def antigravity_session_id(transcript: Path) -> str:
    return transcript.parents[2].name  # <brain>/<session-id>/.system_generated/logs/transcript.jsonl


def antigravity_stale(transcript: Path, since) -> bool:
    full = transcript.with_name("transcript_full.jsonl")
    mtimes = [transcript.stat().st_mtime]
    try:
        if full.is_file():
            mtimes.append(full.stat().st_mtime)
    except OSError:
        pass
    return max(mtimes) < since.timestamp()


class AntigravityFull:
    """transcript_full.jsonl, read only when a compact step was cut. Separates step_index and line-number lookup,
    rejects duplicate step_index entries, and checks type/source/created_at before trusting a recovered field."""

    def __init__(self, transcript: Path):
        self.path = transcript.with_name("transcript_full.jsonl")
        self.by_step: dict | None = None
        self.by_line: dict[int, dict] = {}

    def _load(self) -> None:
        if self.by_step is not None:
            return
        self.by_step = {}
        try:
            with self.path.open(encoding="utf-8", errors="replace") as handle:
                for number, line in enumerate(handle):
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(event, dict):
                        continue
                    self.by_line[number] = event
                    step = event.get("step_index")
                    if step is not None:
                        self.by_step[step] = _AMBIGUOUS if step in self.by_step else event
        except OSError:
            pass  # no full copy: the caller marks what it cannot recover as unknown

    def field(self, event: dict, number: int, name: str):
        """The whole value of a field the compact log cut, or None when missing, ambiguous, or mismatched."""
        self._load()
        step = event.get("step_index")
        full = self.by_step.get(step) if step is not None else self.by_line.get(number)
        if not isinstance(full, dict):
            return None
        if full.get("type") != event.get("type"):
            return None
        if "source" in event and full.get("source") != event.get("source"):
            return None
        if isinstance(event.get("created_at"), str) and full.get("created_at") != event["created_at"]:
            return None
        if name in (full.get("truncated_fields") or []) or name not in full:
            return None
        return full[name]


def antigravity_request(content: str, cut: bool) -> str | None:
    """The prompt inside Antigravity's outer envelope: strip only leading <t3_code_instructions> and trailing
    <runtime_info>, then unwrap <user_request> only when it wraps the whole body, preserving XML inside the prompt.
    Returns None when a cut left a wrapper tag unclosed so harness text can never leak as user input."""
    envelope = AG_ENVELOPE.match(content)
    if envelope:
        body = envelope.group(1)
    elif cut and content.lstrip().startswith("<USER_REQUEST>"):
        return None
    else:
        body = content
    body = AG_LEADING_T3.sub("", body, count=1)
    body = AG_TRAILING_RUNTIME.sub("", body, count=1)
    request = AG_REQUEST.match(body)
    if request:
        return request.group(1).strip()
    if cut and (body.lstrip().startswith(("<t3_code_instructions>", "<user_request>", "<runtime_info>"))
                or body.rstrip().endswith(("</t3_code_instructions>", "</user_request>", "</runtime_info>"))):
        return None  # a wrapper lost one of its boundary tags in the cut
    return body.strip()


def antigravity_prompts(root: Path, since, launches: list[dict], seen_files: set[str] | None = None) -> tuple[list[dict], str]:
    transcripts, unreadable = scan_antigravity(root)
    prompts, malformed = [], 0
    for transcript in transcripts:
        real = os.path.realpath(transcript)
        if seen_files is not None:
            if real in seen_files:
                continue
            seen_files.add(real)
        try:
            if antigravity_stale(transcript, since):
                continue
            session, full = antigravity_session_id(Path(real)), AntigravityFull(transcript)
            with transcript.open(encoding="utf-8", errors="replace") as handle:
                for number, line in enumerate(handle):
                    if not line.strip():
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        malformed += 1
                        continue
                    if not isinstance(event, dict) or event.get("type") != "USER_INPUT" or event.get("source") != "USER_EXPLICIT":
                        continue
                    raw_ts = event.get("created_at")
                    if not isinstance(raw_ts, str):
                        malformed += 1
                        continue
                    ts = parse_ts(raw_ts)
                    if ts is None:
                        malformed += 1
                        continue
                    if ts < since:
                        continue
                    content = event.get("content")
                    cut = "content" in (event.get("truncated_fields") or [])
                    if cut:
                        whole = full.field(event, number, "content")
                        if isinstance(whole, str):
                            content, cut = whole, False
                    if not isinstance(content, str):
                        malformed += 1
                        continue
                    text = antigravity_request(content, cut)
                    if text is None:
                        text, reason = AG_CUT_TEXT, UNKNOWN
                    elif not text:
                        continue
                    else:
                        reason = antigravity_reason(text, ts, launches, session)
                        if reason is None and cut and AG_CUT.search(text):
                            reason = UNKNOWN  # only part of the prompt survived: never counted as mine
                    prompts.append({"ts": ts.isoformat(timespec="seconds"), "tool": "antigravity", "project": None,
                                    "session": session, "text": scrub(text), "excluded": reason})
        except OSError:
            unreadable += 1
    issues = ([f"{unreadable} unreadable"] if unreadable else []) + ([f"{malformed} malformed"] if malformed else [])
    state = f"partial ({', '.join(issues)})" if issues else "ok"
    return prompts, state


def antigravity_reason(text: str, ts, launches: list[dict], session: str | None = None) -> str | None:
    """Antigravity records no origin for a turn, so the machine-written prefixes and the agents' own calls decide."""
    if T3_NOTICE.match(text):
        return "notification"
    if T3_SCHEDULED.match(text):
        return "automation"
    if T3_AGENT_MSG.match(text):
        return "agent-launched"
    if text.startswith(HARNESS):
        return "harness"
    if DELEGATED.match(text):
        return "subagent"
    if t3_sent(text, ts, launches, session):
        return "agent-launched"
    return None


def antigravity_args(args, compact: bool):
    """Tool arguments as the agent sent them: the compact log JSON-encodes each value, the full log does not."""
    if not isinstance(args, dict):
        return {}
    if not compact:
        return args
    decoded = {}
    for key, value in args.items():
        try:
            decoded[key] = json.loads(value) if isinstance(value, str) else value
        except json.JSONDecodeError:
            decoded[key] = value
    return decoded


def antigravity_launches(root: Path, since) -> tuple[list[dict], str | None]:
    """What an Antigravity agent launched: T3 Code launch tools (direct, or through mcp_t3-code_tool_call) and
    `claude -p` / `codex exec` in run_command. Never aborts on unreadable logs; returns an error string instead."""
    try:
        transcripts, unreadable = scan_antigravity(root)
    except OSError as error:
        return [], error.strerror or str(error)
    launches, first_err = [], (f"{unreadable} unreadable" if unreadable else None)
    for transcript in transcripts:
        try:
            if antigravity_stale(transcript, since):
                continue
            full = AntigravityFull(transcript)
            with transcript.open(encoding="utf-8", errors="replace") as handle:
                for number, line in enumerate(handle):
                    if '"tool_calls"' not in line or not (AG_LAUNCH_LINE.search(line) or LAUNCH.search(line) or '"truncated_fields"' in line):
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(event, dict):
                        continue
                    calls, compact = event.get("tool_calls"), True
                    if "tool_calls" in (event.get("truncated_fields") or []):
                        whole = full.field(event, number, "tool_calls")
                        if isinstance(whole, list):
                            calls, compact = whole, False
                    raw_ts = event.get("created_at")
                    ts = parse_ts(raw_ts) if isinstance(raw_ts, str) else None
                    for call in calls if isinstance(calls, list) else []:
                        if not isinstance(call, dict):
                            continue
                        name, args = str(call.get("name", "")), antigravity_args(call.get("args"), compact)
                        tool = AG_T3_TOOL.match(name)
                        resolved_tool = tool.group(1) if tool else ""
                        if tool and resolved_tool == "tool_call":
                            wrapped_name = args.get("name")
                            inner = args.get("arguments")
                            if isinstance(inner, str):
                                try:
                                    inner = json.loads(inner)
                                except json.JSONDecodeError:
                                    inner = None
                            if wrapped_name in T3_LAUNCH_TOOLS:
                                resolved_tool, args = wrapped_name, inner
                            else:
                                args = None
                        if tool:
                            # like Claude's T3 launches: T3 picks the new thread's directory, so only text and time match
                            target = _t3_target(resolved_tool, args)
                            if resolved_tool.endswith("t3_thread_send") and target is None:
                                continue  # a cut send that lost threadId must not match prompts in other sessions
                            launches += [{"command": " ".join(text.split()), "dir": None, "ts": ts,
                                          "any_dir": True, "target_session": target} for text in t3_texts(args)]
                        elif name == "run_command":
                            command = str(args.get("CommandLine", ""))
                            if LAUNCH.search(command):
                                launches += [{**found, "ts": ts} for found in launched(command, args.get("Cwd"))]
        except OSError as error:
            first_err = first_err or (error.strerror or str(error))
    return launches, first_err


def claude_prompts(root: Path, since, launches: list[dict]) -> list[dict]:
    prompts = []
    for transcript in sorted((root / "projects").glob("*/*.jsonl")):  # main sessions only; subagent transcripts live deeper
        if transcript.stat().st_mtime < since.timestamp():
            continue
        events = []
        for line in transcript.open(encoding="utf-8", errors="replace"):
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        synthetic_parents = {
            e.get("parentUuid") for e in events
            if e.get("type") == "assistant" and str(e.get("requestId", "")).startswith("req_syn_")
        }
        first_prompt = next(
            (e.get("content") for e in events if e.get("type") == "queue-operation" and e.get("operation") == "enqueue"),
            next((prompt_text(t) for e in events if e.get("type") == "user" and not e.get("isMeta")
                  for t in _text_of(e.get("message", {}).get("content")) if prompt_text(t)), None),
        )
        session_cwd = next((e.get("cwd") for e in events if e.get("type") == "user" and e.get("cwd")), None)
        started = next((ts for e in events if e.get("type") in ("user", "queue-operation") for ts in [parse_ts(e.get("timestamp") or "")] if ts), None)
        launch = launch_evidence(first_prompt, session_cwd, started, launches)
        for event in events:
            if event.get("type") != "user" or event.get("isMeta"):
                continue
            ts = parse_ts(event.get("timestamp") or "")
            if ts is None or ts < since:
                continue
            content = event.get("message", {}).get("content")
            if isinstance(content, list) and any(isinstance(p, dict) and p.get("type") == "tool_result" for p in content):
                continue
            origin = event.get("origin") if isinstance(event.get("origin"), dict) else {}
            marked_human = origin.get("kind") == "human" or event.get("promptSource") == "typed"
            for raw in _text_of(content):
                text = prompt_text(raw)
                if not text:
                    continue
                if origin.get("kind", "human") != "human" or event.get("promptSource") == "system" or (T3_NOTICE.match(text) and not marked_human):
                    reason = "notification"
                elif T3_SCHEDULED.match(text) and not marked_human:
                    reason = "automation"
                elif T3_AGENT_MSG.match(text) and not marked_human:
                    reason = "agent-launched"
                elif text.startswith(HARNESS):
                    reason = "harness"
                elif DELEGATED.match(text):
                    reason = "subagent"
                elif event.get("entrypoint") == "sdk-cli":
                    reason = "non-interactive"
                elif t3_sent(text, ts, launches, transcript.stem):
                    reason = "agent-launched"
                elif event.get("uuid") in synthetic_parents:
                    reason = "replayed"
                elif origin.get("kind") == "human" or event.get("promptSource") == "typed":
                    reason = None  # the harness recorded a human turn in this session
                elif launch == "linked":
                    reason = "agent-launched"
                elif launch == "unlinked" and prefix_key(text) == prefix_key(first_prompt or ""):
                    reason = "unknown"  # an agent sent this text elsewhere; nothing in this session settles it
                else:
                    reason = None
                prompts.append({"ts": ts.isoformat(timespec="seconds"), "tool": "claude", "project": event.get("cwd") or transcript.parent.name,
                                "session": transcript.stem, "text": scrub(text), "excluded": reason})
    return prompts


def codex_session_reason(meta: dict) -> str | None:
    if not isinstance(meta.get("source"), str) or meta.get("thread_source") in CODEX_NOT_HUMAN_THREADS:
        return "subagent"  # guardian reviews and spawned subagents carry an object source or a subagent thread
    if meta.get("originator") == "codex_exec":
        return "non-interactive"
    return None


def codex_prompts(root: Path, since, launches: list[dict]) -> list[dict]:
    files = list((root / "sessions").glob("*/*/*/rollout-*.jsonl")) + list((root / "archived_sessions").glob("rollout-*.jsonl"))
    automation_prompts = []
    for manifest in (root / "automations").glob("*/automation.toml"):
        match = re.search(r'^prompt\s*=\s*"(.{20,80})', manifest.read_text(encoding="utf-8"), re.MULTILINE)
        if match:
            automation_prompts.append(match.group(1)[:60])
    prompts = []
    for rollout in sorted(files):
        if rollout.stat().st_mtime < since.timestamp():
            continue
        cwd = session = None
        session_reason = None
        with rollout.open("rb") as handle:
            for raw in handle:
                head = raw[:300]
                if b'"type":"session_meta"' in head and session is None:
                    meta = json.loads(raw)["payload"]
                    cwd, session = meta.get("cwd"), meta.get("id")
                    session_reason = codex_session_reason(meta)
                elif b'"item_completed"' in head and b'"UserMessage"' in raw[:900]:
                    event = json.loads(raw)
                    ts = parse_ts(event.get("timestamp") or "")
                    if ts is None or ts < since:
                        continue
                    item = event["payload"]["item"]
                    raw_text = "\n".join(part.get("text", "") for part in item.get("content", []) if part.get("type") == "text").strip()
                    request = CODEX_REQUEST.search(raw_text)
                    text = (request.group(1) if request else raw_text).strip()
                    if not text:
                        continue
                    candidates = (raw_text, text) if raw_text != text else (text,)
                    if session_reason:
                        reason = session_reason
                    elif "client_id" not in item and any(HEARTBEAT.match(t) for t in candidates):
                        reason = "automation"  # a Codex heartbeat automation posting into this thread
                    elif "client_id" not in item and any(T3_SCHEDULED.match(t) for t in candidates):
                        reason = "automation"  # a T3 Code scheduled task
                    elif "client_id" not in item and any(T3_AGENT_MSG.match(t) for t in candidates):
                        reason = "agent-launched"  # an agent elsewhere sent it through T3 Code
                    elif any(DELEGATED.match(t) for t in candidates):
                        reason = "subagent"
                    elif "client_id" not in item and any(T3_NOTICE.match(t) for t in candidates):
                        reason = "notification"  # T3 posts these with no client_id, like a prompt typed in T3; one typed in Codex has it
                    elif "client_id" not in item and any(t3_sent(t, ts, launches, session) for t in candidates):
                        reason = "agent-launched"  # a lead in another session sent it with t3_thread_send
                    elif any(prompt in raw_text for prompt in automation_prompts):
                        reason = "automation"
                    else:
                        reason = None
                    prompts.append({"ts": ts.isoformat(timespec="seconds"), "tool": "codex", "project": cwd, "session": session,
                                    "text": scrub(text), "excluded": reason})
    return prompts


def label(kind: str, path: Path) -> str:
    try:
        return f"{kind} ~/{path.relative_to(home())}"
    except ValueError:
        return f"{kind} {path}"


def kind_of(path: Path) -> str | None:
    """claude for a Claude config dir (it has projects/), codex for a Codex home (it has sessions/), antigravity for
    an Antigravity brain dir (or the dir that holds it): session dirs with a .system_generated transcript."""
    if (path / "projects").is_dir():
        return "claude"
    if (path / "sessions").is_dir() or (path / "archived_sessions").is_dir():
        return "codex"
    if path.is_dir() and ((path.name == "brain" and path.parent.name.startswith("antigravity"))
                          or (path.name.startswith("antigravity") and (path / "brain").is_dir()) or antigravity_transcripts(path)):
        return "antigravity"
    return None


def antigravity_brains() -> tuple[list[Path], list[dict]]:
    """The standalone CLI's and the IDE's brain dirs, and each T3 Code Antigravity profile's, plus discovery errors."""
    brains, errors = [], []
    gemini = home() / ".gemini"
    if gemini.is_dir():
        try:
            with os.scandir(gemini) as entries:
                for entry in entries:
                    if entry.name.startswith("antigravity") and entry.is_dir():
                        brain = Path(entry.path) / "brain"
                        if brain.is_dir():
                            brains.append(brain)
        except OSError as error:
            errors.append({"kind": "invalid", "label": label("antigravity", gemini), "state": f"unknown ({error.strerror or error})"})
    t3_ag = home() / ".t3" / "userdata" / "providers" / "antigravity"
    if t3_ag.is_dir():
        try:
            with os.scandir(t3_ag) as entries:
                for entry in entries:
                    if entry.is_dir():
                        brain = Path(entry.path) / "antigravity-acp" / "brain"
                        if brain.is_dir():
                            brains.append(brain)
        except OSError as error:
            errors.append({"kind": "invalid", "label": label("antigravity", t3_ag), "state": f"unknown ({error.strerror or error})"})
    return sorted(brains), errors


def sources(home_only: bool) -> list[dict]:
    """Where my sessions live: this HOME's Claude, Codex and Antigravity dirs, then each line of retro-sources.txt, in order.
    A listed line that names nothing readable stays in the list with its state, so the gap shows."""
    found = [{"kind": "claude", "path": p} for p in sorted(home().glob(".claude*")) if p.is_dir() and kind_of(p) == "claude"]
    if (home() / ".codex").is_dir():
        found.append({"kind": "codex", "path": home() / ".codex"})
    ag_dirs, ag_errors = antigravity_brains()
    found += [{"kind": "antigravity", "path": p} for p in ag_dirs]
    found += ag_errors
    listing = config_dir() / "retro-sources.txt"
    lines = [] if home_only or not listing.is_file() else listing.read_text(encoding="utf-8").splitlines()
    for line in lines:  # then dedupe: a symlinked dir or a listed home dir is read once
        words = line.split()
        if not words or words[0].startswith("#"):
            continue
        if words[0] == "ssh" and len(words) in (2, 3):
            found.append({"kind": "ssh", "host": words[1], "user": words[2] if len(words) == 3 else None})
            continue
        if len(words) != 1:
            found.append({"kind": "invalid", "label": line.strip(), "state": "unknown (not a path or `ssh <host> [user]`)"})
            continue
        path = Path(os.path.expanduser(words[0]))
        try:
            kind = kind_of(path)
        except OSError as error:
            found.append({"kind": "invalid", "label": label("path", path), "state": f"unknown ({error.strerror or error})"})
            continue
        if kind is None:
            found.append({"kind": "invalid", "label": label("path", path), "state": "unknown (no Claude projects/, Codex sessions/ or Antigravity brain/ there)"})
        else:
            if kind == "antigravity" and path.name != "brain" and (path / "brain").is_dir():
                path = path / "brain"  # the same dir discovery finds, so it is read once
            found.append({"kind": kind, "path": path})
    unique, seen = [], set()
    for source in found:
        key = os.path.realpath(source["path"]) if "path" in source else id(source)
        if key not in seen:
            seen.add(key)
            unique.append(source)
    return unique


def ssh_label(source: dict) -> str:
    return " ".join(["ssh", source["host"], *([source["user"]] if source["user"] else [])])


def remote_prompts(source: dict, window: str, tool: str, pattern: str | None) -> tuple[list[dict], str]:
    """Run `kitchen retro` on the remote host over ssh (KITCHEN_SSH stands in for ssh in tests).
    Its prompts come back classified; the state says whether it could be read."""
    command = ["kitchen", "retro", "--json", "--include-automated", "--home-only", "--since", window, "--tool", tool]
    if pattern:
        command += ["--match", pattern]
    # a non-interactive shell does not read the profile, so add the dir `kitchen install` links into
    remote = 'PATH="$HOME/.local/bin:$PATH" ' + shlex.join(command)
    ssh = [os.environ.get("KITCHEN_SSH") or "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
           *(["-l", source["user"]] if source["user"] else []), source["host"], remote]
    try:
        result = subprocess.run(ssh, capture_output=True, text=True, timeout=SSH_TIMEOUT, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return [], f"unknown (no answer in {SSH_TIMEOUT}s)"
    except OSError as error:
        return [], f"unknown ({error.strerror or error})"
    errors = [line for line in result.stderr.splitlines() if line.strip()]
    if result.returncode == 255:
        return [], "unreachable"
    if result.returncode != 0:
        return [], f"unknown (exit {result.returncode}: {scrub(errors[-1])[:120] if errors else 'no message'})"
    try:
        prompts = json.loads(result.stdout)
        if not (isinstance(prompts, list) and all(isinstance(p, dict) and {"ts", "tool", "text", "excluded"} <= p.keys() for p in prompts)):
            raise ValueError
    except ValueError:
        return [], "unknown (output is not kitchen retro JSON)"
    # ssh adds its own stderr lines (host-key warnings, "Connection closed"), so the coverage line need not be last
    coverage = next((match for line in reversed(errors) for match in [REMOTE_SOURCES.search(line)] if match), None)
    if coverage is None:
        return [], "unknown (no coverage line from the remote)"
    name = ssh_label(source)
    for p in prompts:
        p["source"] = f"{name}: {p.get('source', '?')}"
        p["text"] = scrub(str(p["text"]))
    return prompts, f"ok [{coverage.group(1)}]"


def collect(window: str, tool: str, pattern: str | None, include_automated: bool = False,
            home_only: bool = False) -> tuple[list[dict], dict]:
    """Prompts to show, and coverage: how many were included and excluded, by reason, and each source's state."""
    since = parse_since(window)
    found, states, reported_roots, seen_ag = [], [], set(), set()
    listed = sources(home_only)
    launches, launch_errors = agent_launches(since, [s["path"] for s in listed if s["kind"] == "claude"],
                                             [s["path"] for s in listed if s["kind"] == "antigravity"])
    readers = {"claude": claude_prompts, "codex": codex_prompts, "antigravity": antigravity_prompts}
    for source in listed:
        if source["kind"] in readers and tool in ("all", source["kind"]):
            name = label(source["kind"], source["path"])
            reported_roots.add(os.path.realpath(source["path"]))
            try:
                if source["kind"] == "antigravity":
                    prompts, state = antigravity_prompts(source["path"], since, launches, seen_ag)
                else:
                    prompts, state = readers[source["kind"]](source["path"], since, launches), "ok"
            except OSError as error:
                prompts, state = [], f"unknown ({error.strerror or error})"
            found += [{**p, "source": name} for p in prompts]
        elif source["kind"] == "ssh":
            name = ssh_label(source)
            prompts, state = remote_prompts(source, window, tool, pattern)
            found += prompts
        elif source["kind"] == "invalid":
            name, state = source["label"], source["state"]
        else:
            continue
        states.append({"source": name, "state": state})
    for err in launch_errors:
        if os.path.realpath(err["path"]) not in reported_roots:
            states.append({"source": label(err["kind"], err["path"]), "state": f"unknown (launch scan: {err['error']})"})
    if pattern:
        regex = re.compile(pattern, re.IGNORECASE)
        found = [p for p in found if regex.search(p["text"])]
    excluded = Counter(p["excluded"] for p in found if p["excluded"])
    coverage = {"included": sum(1 for p in found if not p["excluded"]), "excluded": {r: excluded[r] for r in REASONS if excluded[r]},
                "unknown": excluded[UNKNOWN], "sources": states}
    shown = found if include_automated else [p for p in found if not p["excluded"]]
    if not include_automated:
        for p in shown:
            del p["excluded"]
    return sorted(shown, key=lambda p: p["ts"]), coverage


def coverage_line(coverage: dict) -> str:
    reasons = ", ".join(f"{reason} {count}" for reason, count in coverage["excluded"].items()) or "none"
    read = ", ".join(f"{s['source']} {s['state']}" for s in coverage["sources"]) or "none"
    return (f"{coverage['included']} prompts included · {sum(coverage['excluded'].values())} excluded ({reasons})"
            f" · {coverage['unknown']} unknown provenance · sources: {read}")


def render(prompts: list[dict], full: bool, coverage: dict) -> str:
    lines = []
    width = max((len(p["tool"]) for p in prompts), default=6)  # "antigravity" only widens the column when it shows
    for p in prompts:
        text = p["text"] if full else p["text"].replace("\n", " ⏎ ")[:300]
        project = Path(p["project"]).name if p["project"] else "?"
        tag = f"[{p['excluded']}] " if p.get("excluded") else ""
        lines.append(f"{p['ts'][:16]}  {p['tool']:<{width}} {project:<24} {tag}{text}")
    lines.append(coverage_line(coverage))
    return "\n".join(lines)
