---
name: teammates
description: Create and maintain a workspace's TEAMMATES.md, the one directory of standing agent workers and outside teammates that Claude and Codex both read, and set up new workers. Use when creating a workspace's directory, adding a project or component worker, recording a replaced session or chat, or retiring or moving a worker.
metadata:
  uuid: "dd527176-b376-43ef-8121-2c23d2af9f2b"
---

# Teammates

`TEAMMATES.md` at the workspace root is the only directory of who works on what and
where to reach them. Claude and Codex read the same file, so neither platform keeps its
own roster. Instruction files link to it and never copy its rows.

## What the file holds

Use [the template](references/TEAMMATES.template.md). It has four parts:

- **Directory:** one row per standing worker: name, one-line responsibility, Codex chat
  ID, Claude session ID, and where it works when the name does not already say so. IDs are last known addresses; blank
  means unrecorded. An ID verifies identity, not delivery.
- **Teammates elsewhere:** agents in other workspaces, with location and what to use
  them for.
- **Working together:** this workspace's coordination policy: who may write where,
  whether workers may message each other on their own or only when the human asks,
  model roles, and any required consultations. Policy specific to the workspace lives
  here; the mechanics below are the skill's.
- **Messaging:** how each platform reaches a worker (see below).

## Tracked or generated

If the workspace lives on one machine, keep the file in git and maintain it by hand
with this skill. If the workspace is cloned to several machines, IDs differ per machine:
generate the file on each machine from a tracked template and untracked local
configuration, keep the generated file out of git, and change the rules in the template,
not in the generated file. The generator must carry recorded IDs forward, matched by
worker name, so regenerating never erases an address. Say at the top of the file which case applies.

## Add a worker

1. Give the worker a plain name and a place to work: a directory, repository, or
   component it owns.
2. If it works in a subdirectory of the workspace, write that directory's `AGENTS.md`.
   Both platforms load instruction files from the workspace root down to the working
   directory, so the worker also sees the parent instructions. Its file must say first
   which role it has and which parent rules still apply, then its purpose, where it may
   write, and how it hands results to the workspace's owner of shared files.
3. Add its row with blank IDs.
4. The human starts the session or chat in the worker's working directory. Record an ID
   only after the worker has answered in its own session.

## Update, retire, move

- Record a replaced chat's or session's ID after verifying the assignment. Keep no old
  address tables anywhere else.
- Retiring a worker removes its row; its files stay until the human decides. Archiving
  or deleting chats is the human's.
- When a worker or teammate moves, edit its row so it reads as true now.

## Messaging mechanics

- `@name` means the standing worker in the directory, not a new subagent.
- Combine related requests into one message per worker per round.
- **Claude:** `SendMessage` to the worker's session title as listed by `ListAgents`. If it
  is absent, find the session with `list_sessions`, send once to its `local_…` ID to wake
  it, then use names again; update the row if the verified ID differs. End each message
  with your worker name as the reply address. Claude Desktop refuses more than about ten
  sends per user turn and does not queue them.
- **Codex:** send to the recorded chat ID with the session's thread tools; links use
  `codex://threads/<ID>`. Resolve ambiguous chat titles by ID. Codex thread tools do not
  reach Claude sessions.
- If a destination or tool is unavailable, report that and fall back to files. Never
  claim delivery without a successful tool result.

## Boundaries

A directory entry does not authorize work or widen a task. Do not message workers to
verify or update entries unless the workspace's policy or the human allows it.
