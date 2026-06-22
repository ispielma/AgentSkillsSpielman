---
name: grab-skill
description: Pull skills into the AgentSkillsSpielman source-of-truth repository from external, global, or project-local skill directories. Use when inspecting an incoming skill, importing a new skill, choosing a filing location, resolving import conflicts, or updating an existing source skill only when metadata.uuid matches.
metadata:
  uuid: "5091d9be-1807-47f2-bda4-68255e2665ba"
---

# Grab Skill

Use this skill for project/global/external-to-source workflows: outside skill directory -> AgentSkillsSpielman.

For the opposite direction, where AgentSkillsSpielman should install or refresh skills into a project, use `install-skill-spielman`.

## No-Context Invocation

If the user does not identify a skill to inspect, import, or update from, ask what skill to use and stop. Accept either a skill name from `~/.agents/skills/<name>` or a path to a skill directory containing `SKILL.md`.

## Required Workflow

Use this skill's bundled `scripts/manage-skills` for deterministic inspection, copying, UUID checks, conflict reporting, and validation. Resolve the skill directory first and run the script by path; do not run bare `scripts/manage-skills` from an arbitrary project working directory.

The installed copy uses `agents/spielman.yaml` to find the AgentSkillsSpielman source repository. In this skill, use only these modes:

- `inspect`
- `grab`
- `update`

Do not use `install`, `install-set`, or `refresh` from this skill. Those modes push AgentSkillsSpielman skills into projects and belong to `install-skill-spielman`.

1. Inspect the incoming skill before copying:

```bash
<grab-skill>/scripts/manage-skills inspect <skill-name-or-path>
```

Inspect reports detected project-level protocol references such as `.agents/protocols/results_contract.md`. The manager maps flat incoming protocol references to `protocols/writing/<file>` in AgentSkillsSpielman.

For multiple project-local skills, pass each skill directory explicitly after reviewing the proposed imports:

```bash
<grab-skill>/scripts/manage-skills grab --category writing \
  /path/to/project/.agents/skills/skill1 \
  /path/to/project/.agents/skills/skill2 \
  /path/to/project/.agents/skills/skill3
```

2. If the incoming skill is a symlink, refuse to copy it. A symlinked skill is already a reference to another source and should not be copied into this repository.
3. If the user provided only the skill source, read the inspected metadata and choose a proposed location. Show the user the skill name, description, source path, proposed destination, missing UUID status, and any detected protocol imports, then ask for confirmation before importing.
4. Import only after the user confirms the destination:

```bash
<grab-skill>/scripts/manage-skills grab --category writing <skill-name-or-path> [<skill-name-or-path>...]
```

5. If the incoming skill lacks `metadata.uuid`, `grab` assigns a new UUID in the AgentSkillsSpielman copy after confirming that it does not collide with existing source skills.
6. By default, `grab` and `update` do not copy the incoming `agents/spielman.yaml`. They preserve the source repository's Spielman metadata, or create the default file for a new source skill. This avoids importing project-local `source_repo` and `preserve` state.
7. Copy incoming `agents/spielman.yaml` only if the user explicitly requests it:

```bash
<grab-skill>/scripts/manage-skills grab --copy-spielman-yaml --category writing <skill-name-or-path>
<grab-skill>/scripts/manage-skills update --replace --copy-spielman-yaml <skill-name-or-path>
```

8. If the incoming skill references `.agents/protocols/<file>`, `grab` copies the referenced project protocol into `protocols/writing/<file>`, declares it in `agents/spielman.yaml`, and rewrites the copied `SKILL.md` reference to `.agents/protocols/writing/<file>`.
9. If the destination already exists, stop and show the user the existing and incoming metadata. Ask whether to replace, choose another destination/name, or stop.
10. Use `--replace` only after the user explicitly confirms replacing the existing skill.
11. After import, the script validates only the grabbed or updated source skill(s) and their declared protocol dependencies. Report the validation result.
12. To update an existing AgentSkillsSpielman skill from a copied project/global skill, use `update`; it only replaces a source skill with the same `metadata.uuid`:

```bash
<grab-skill>/scripts/manage-skills update --replace <skill-name-or-path>
```

Use `update` instead of `grab --replace` when the incoming skill is intended to be the same skill identity as an existing source skill.

## Filing Locations

Use these default buckets:

- `support`: meta or repo-management skills, such as skills that create, install, find, copy, or manage skills.
- `engineering`: software engineering, testing, review, refactoring, architecture, frontend, and development workflow skills.
- `productivity`: planning, PRDs, issues, writing, interviewing, and personal workflow skills.
- `writing`: manuscript, LaTeX, bibliography, editing, peer-review, coauthor, and publication workflow skills.
- `experimental`: unstable, exploratory, or intentionally provisional skills.

When a better repository-relative parent path is needed, use:

```bash
<grab-skill>/scripts/manage-skills grab --dest-dir skills/<path> <skill-name-or-path>
```

## Conflict Handling

The script does not overwrite by default. On conflict, compare the reported metadata:

```text
existing: <destination>/SKILL.md
incoming: <source>/SKILL.md
```

Ask the user before replacing. To replace after confirmation:

```bash
<grab-skill>/scripts/manage-skills grab --replace --category writing <skill-name-or-path>
```
