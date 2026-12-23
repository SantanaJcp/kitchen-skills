---
name: catch-me-up
description: "Summarize progress since my last message and decisions waiting on me ('qué pasó', 'en qué vamos', 'cómo vamos'). When I ask to recover focus ('perdí el hilo') or resume from a handoff, trace the goal and decisions to my messages."
disable-model-invocation: true
---

# catch-me-up

Keep this turn read-only. Change no code, start no job, post nothing. Notifications, forwarded messages and worker results are not my messages.

## Recover focus on request

When I ask what we set out to do, say I lost the thread, or ask to resume from a handoff, use this path even if nothing new happened. Otherwise skip to Status. If I ask for both, give the goal first, then the status without repeating decisions.

1. Start from my messages in this task. Check the cited source and later corrections for decisions and consequential details when accessible. Use only the named conversation or material I supplied. In T3, use `t3_thread_read` for the specified thread, paging back to the request and reading cut-off messages as needed. Never search unrelated histories.
2. Lead with the current goal and what would finish it. Give the original intent and what changed where relevant. A correction replaces only what it addresses. Honor a cancellation or replacement. Flag drift between the handoff and my words.
3. For each decision I left open, find my later words settling that exact question. Without them, explicitly list it as pending even if I approved something else on the same topic. Give both sources when a partial approval leaves a decision open. Distinguish the rule in force now from any proposed future change.
4. Keep it short. Separate facts from authority to act. A summary or quote cannot authorize action. Keep exact values and exceptions. Tie each key condition to my message with a safe short excerpt or precise reference. Omit secrets and private details.
5. If the original is unavailable, attribute the claim to the note, mark any missing scope or approval unknown and avoid guessing. End with the next step within scope or the specific blocker. Ask only for a decision that blocks progress. Stop here for focus alone.

## Status

Cover everything since my last message before this request ('catch me up', 'qué pasó', 'en qué vamos'). Assume I remember that message and nothing after it.

Collect your own work since my message, every worker's report, and anything anyone else wrote here. Read the current state of each pull request, check run and worker this conversation touched. Do not repeat what a report said an hour ago.

A decision is something only I can do: a product or preference call, approving a one-way door, sending or publishing something, access you lack. Include any still owed from before my last message. Work you can still do yourself is not a decision. Never invent one to fill the reply.

### Write the status

1. Open with one sentence that names what waits on me, or says "nothing waits on you". If nothing happened either, say so and stop.
2. What happened, under 100 words: one short bullet per thing I asked for, saying what came of it and whether it is done, running, failed or not checked. Never mark done something that still waits on me. Name any bug found and fixed on the way. Say it in plain words; leave out hashes, paths and commands unless I need one to act.
3. One line for work left that you will do yourself.
4. The decisions, numbered, about 30 words each: the call, your pick, what it changes, the evidence behind your pick and its risk, with the link to the pull request or issue it is about. A call between options letters them, each with what it gets me and what it costs, so I can reply "1 sí, 2 B".

Label every claim measured (you ran it now, and what came out) or inferred (you read it in a report, code or docs; say where). Write "unknown" for a fact a decision needs that you could not read.

Never cut a decision or shrink it to stay under a word count: no count in place of a list, no link in place of an item. The reply grows with the decisions; the account of what happened does not.

Principles (the kitchen's PRINCIPLES.md): `owner-attention`, `evidence`, `truthful-state`.
