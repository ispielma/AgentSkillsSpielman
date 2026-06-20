---
name: grab-skill
description: Copy an external or global agent skill into the AgentSkillsSpielman source-of-truth repository, choose an appropriate filing location, handle conflicts, and validate the imported skill.
---

# Grab Skill

Use this skill to import one skill into the AgentSkillsSpielman repository.

## No-Context Invocation

If the user does not identify a skill to copy, ask what skill to copy and stop. Accept either a skill name from `~/.agents/skills/<name>` or a path to a skill directory containing `SKILL.md`.

## Required Workflow

Use `scripts/grab-skill` for deterministic inspection, copying, conflict reporting, and validation.

1. Inspect the source skill before copying:

```bash
scripts/grab-skill inspect <skill-name-or-path>
```

2. If the source is a symlink, refuse to copy it. A symlinked skill is already a reference to another source and should not be copied into this repository.
3. If the user provided only the skill source, read the inspected metadata and choose a proposed location. Show the user the skill name, description, source path, and proposed destination, then ask for confirmation before importing.
4. Import only after the user confirms the destination:

```bash
scripts/grab-skill import --category engineering <skill-name-or-path>
```

5. If the destination already exists, stop and show the user the existing and incoming metadata. Ask whether to replace, choose another destination/name, or stop.
6. Use `--replace` only after the user explicitly confirms replacing the existing skill.
7. After import, the script runs `scripts/validate-skills`. Report the validation result.

## Filing Locations

Use these default buckets:

- `root`: meta or repo-management skills, such as skills that create, install, find, copy, or manage skills.
- `engineering`: software engineering, testing, review, refactoring, architecture, frontend, and development workflow skills.
- `productivity`: planning, PRDs, issues, writing, interviewing, and personal workflow skills.
- `experimental`: unstable, exploratory, or intentionally provisional skills.

When a better repository-relative parent path is needed, use:

```bash
scripts/grab-skill import --dest-dir skills/<path> <skill-name-or-path>
```

## Conflict Handling

The script does not overwrite by default. On conflict, compare the reported metadata:

```text
existing: <destination>/SKILL.md
incoming: <source>/SKILL.md
```

Ask the user before replacing. To replace after confirmation:

```bash
scripts/grab-skill import --replace --category engineering <skill-name-or-path>
```
