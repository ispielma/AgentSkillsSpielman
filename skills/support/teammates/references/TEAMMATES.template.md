# Teammates

The single directory of standing workers and outside teammates for Claude and Codex.
Read it before coordinating; link to it rather than copying rows. Maintained with the
`teammates` skill. <State whether this file is tracked and edited by hand, or generated
per machine and untracked, and from what.>

## Directory

IDs are last known addresses; blank means unrecorded. An ID verifies identity, not
delivery. Drop the "Works in" column when each worker's name already says where it works.

| Worker | Works in | Responsibility | Codex chat ID | Claude session ID (last known) |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

## Teammates elsewhere

| Teammate | Location | Use for |
| --- | --- | --- |
|  |  |  |

## Working together

<This workspace's policy: who writes where, how results reach the owner of shared files,
whether workers message each other directly or only when the human asks, model roles,
and required consultations.>

## Messaging

- `@name` means the standing worker above, not a new subagent. Combine related requests
  into one message per worker per round.
- **Claude:** `SendMessage` to the session title in `ListAgents`; if absent, find it with
  `list_sessions` and send once to its `local_…` ID. End with your worker name as the
  reply address. About ten sends per user turn at most.
- **Codex:** send to the recorded chat ID with the thread tools; links use
  `codex://threads/<ID>`. Resolve ambiguous chat titles by ID.
- If unavailable, say so and use files. Never claim delivery without a successful result.
