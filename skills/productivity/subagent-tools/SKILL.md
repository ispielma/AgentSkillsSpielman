---
name: subagent-tools
description: Default tool-use policy for repository information gathering. Use before read, search, list, inspect, or exploratory commands unless direct output is guaranteed exact and small, the read is mandatory skill/instruction disclosure, or the command is final verification, approval/security-sensitive, or destructive. When uncertain, use this skill.
metadata:
  uuid: "e7a2b733-94d9-4a2c-8fb2-5f4423d1c1e4"
---

# Subagent Tools

Default to this skill for information-gathering tool calls.

Before any read, search, list, inspect, or exploratory command, route through
`tool_probe.py` unless one of these exceptions applies:

- Exact small file read needed for mandatory instructions or skill disclosure.
- Final verification such as tests, analysis, `git diff`, or `git status`.
- Approvals, credentials, security-sensitive commands, or destructive actions.
- Direct command output is guaranteed to be exactly the requested answer.

Do not decide based on whether you can parse the raw output. Decide based on
whether the raw output is likely to include extra information beyond the
immediate answer.

`tool_probe.py` runs an agent-mediated tool pass and returns only the compact
answer and evidence needed for the current task. The bundled harness now uses a
staged readout flow: first the agent gathers information with tools and replies
with a simple completion marker, then the harness asks short follow-up
questions one at a time for the direct answer, evidence, uncertainty, and next
probe. Those answer-only follow-up turns automatically disable reasoning effort
to keep the readout phase fast. Because an agent is involved, treat results as
non-deterministic and inspect cited evidence before relying on the answer.

## Wrapper

Command:

```sh
python scripts/tool_probe.py -q "where?" -c "rg pattern path" -p path -o ro -lim 3
```

`scripts/tool_probe.py` is relative to this skill directory. If running it from
the skill directory instead of the target workspace, pass
`--workspace <workspace-root>`.

Options:

- `-q`: short information wanted
- `-c`: suggested command or probe
- `-p`: path hint; repeat as needed
- `-o`: `ro` or `ww`; use `ww` only for scoped writes
- `-lim`: max evidence items, 0-8
- `--max-tokens`: completion token budget passed to the bundled runner; omit it
  to use the runner's smart default
- `--progress`: `auto`, `never`, or `always`; `auto` emits stderr heartbeats
  in TTY sessions so long-running healthy probes are observable without
  corrupting stdout JSON
- `--progress-interval`: seconds between stderr heartbeats while the current
  turn is still running
- `--workspace`: target workspace root, when different from the current shell
  directory

The wrapper asks the bundled runner to gather with tools, then reads out the
result one field at a time and returns normalized compact JSON:

- `a`: direct answer, short
- `e`: evidence array of `[path,line,snippet]`
- `u`: uncertainty string, if any
- `n`: next narrow probe string, if any
- `c`: commands/tools used, as strings

The runner needed by `tool_probe.py` is bundled in this skill. Do not install,
load, or call `local-subagents` for this skill.

Normal `tool_probe.py` runs clean up their temporary `.subagent-tools/agents`
state JSON and log files after the compact result is emitted. Use `--meta` only
when local token/time metadata is needed and you are deliberately inspecting the
run.

`tool_probe.py` keeps stdout reserved for the final compact JSON. When progress
reporting is enabled, it writes heartbeat lines to stderr with the agent id,
status, activity phase, and LM Studio wait hints so PTY-based controllers can
distinguish a slow healthy run from a hang.

Ask for evidence, not prose. Use `--meta` only when local token/time metadata is
needed.

## Final response

Start the final assistant response with this exact prefix:

```text
using `subagent-tools`
```

Do not use this prefix in interim progress updates or tool-running commentary.
