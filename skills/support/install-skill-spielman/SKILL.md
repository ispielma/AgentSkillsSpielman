---
name: install-skill-spielman
description: List and install skills from the AgentSkillsSpielman repository. Use when the user asks to see available Spielman skills or skillsets, install one or more skills into a project, install one or more skillsets into a project, set up project-local .agents/skills symlinks, or keep project skills linked to the AgentSkillsSpielman source of truth.
---

# Install Skill Spielman

Use this skill to manage skills from the AgentSkillsSpielman repository.

## No-Context Invocation

If the user invokes this skill with no added context, respond with this menu and stop:

```text
What do you want me to do?
1. List skills
2. List skillsets
3. Install one or more skills
4. Install one or more skillsets
```

## Operating Model

Install skills by creating symlinks in the target project's `.agents/skills` directory. Do not copy skill directories unless the user explicitly asks for a vendored snapshot.

This keeps AgentSkillsSpielman as the source of truth. When a skill is improved in AgentSkillsSpielman, projects linked to that skill see the update without resyncing copied files.

## Commands

Use the bundled shell scripts in `scripts/` for all listing and installation work. From the AgentSkillsSpielman repository root, the same commands are available under the root `scripts/` directory.

List available skills:

```bash
scripts/list-skills
```

List available skillsets:

```bash
scripts/list-skillsets
```

Install one or more skills into the current project with a single command:

```bash
scripts/install-skills tdd test-cleanup
```

The singular compatibility wrapper accepts the same multi-skill arguments:

```bash
scripts/install-skill tdd test-cleanup
```

Install one or more skills into a specific project:

```bash
scripts/install-skills --project /path/to/project tdd test-cleanup
```

Install one or more skillsets into the current project:

```bash
scripts/install-skillsets labscript
```

Install one or more skillsets into a specific project:

```bash
scripts/install-skillsets --project /path/to/project labscript default
```

## Resolution Rules

For skills, accept either a skill name or a repository-relative skill path:

```text
tdd
skills/engineering/tdd
```

For skillsets, accept either a skillset name or a repository-relative skillset path:

```text
labscript
skillsets/labscript.yaml
```

If a name is ambiguous, stop and ask the user which path they want.

## Installation Rules

1. Resolve requested skills or skillsets against the AgentSkillsSpielman repository.
2. Create the target directory if needed:

```text
<project>/.agents/skills/
```

3. Create one symlink per skill:

```text
<project>/.agents/skills/<skill-name> -> <AgentSkillsSpielman>/skills/<category>/<skill-name>
```

4. If the target entry already exists, do not overwrite it. Report the conflict and ask the user whether they want to replace it.
5. After installation, tell the user that Codex should detect the new skills automatically, but a restart or force reload may be needed if they do not appear.

## Skillsets

Skillsets live in `skillsets/*.yaml` at the AgentSkillsSpielman repository root. They are convenience bundles for the installer; Codex does not read them natively.

The scripts support the simple repository-local format:

```yaml
name: labscript
description: Skills commonly used while working on the labscript suite.
skills:
  - skills/engineering/narrow-patch
  - skills/engineering/code-quality-review
```
