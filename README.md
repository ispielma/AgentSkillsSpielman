# AgentSkillsSpielman

Personal source-of-truth repository for Spielman agent skills.

This repository is for developing, reviewing, validating, and distributing custom skills. It is not meant to be used directly as a global installed skills directory. Keep global skills lean, and import only the skills needed by each working project.

## Directory Layout

```text
AgentSkillsSpielman/
├── AGENTS.md
├── README.md
├── CONTEXT.md
├── skills/
│   ├── engineering/
│   ├── productivity/
│   ├── experimental/
│   └── support/
│       ├── find-skills/
│       ├── grab-skill/
│       ├── install-skill-spielman/
│       └── skill-creator-awesome/
├── skillsets/
│   ├── all.yaml
│   ├── default.yaml
│   └── labscript.yaml
├── scripts/
│   ├── install-skill
│   ├── install-skills
│   ├── install-skillset
│   ├── list-skillsets
│   ├── list-skills
│   └── validate-skills
├── templates/
│   └── skill/
└── tests/
```

## Skill Shape

Each real skill should be a self-contained directory:

```text
skills/<domain>/<skill-name>/
skills/support/<skill-name>/
├── SKILL.md
├── agents/
│   └── openai.yaml
├── scripts/
├── references/
└── assets/
```

Only `SKILL.md` is required. Add `agents/openai.yaml` for UI metadata. Add `scripts/`, `references/`, and `assets/` only when they directly support the skill.

## Naming

Use lowercase hyphenated names:

```text
narrow-patch
code-quality-review
architecture-deepening
skill-review
```

The skill folder name should match the `name:` value in `SKILL.md`.

## Installing Skills Into A Project

Use project-local skill symlinks for most work. The canonical installer lives in:

```bash
skills/support/install-skill-spielman/scripts/install-skills
```

The same installer is exposed from the repository root:

```bash
scripts/install-skills
```

Install one or more skills:

```bash
skills/support/install-skill-spielman/scripts/install-skills --project /path/to/project tdd test-cleanup
```

Install one or more named bundles:

```bash
skills/support/install-skill-spielman/scripts/install-skillsets --project /path/to/project labscript
```

This keeps:

```text
~/.agents/skills/
```

small, while each project gets:

```text
project/.agents/skills/
```

with only the skills it actually needs, as symlinks back to this source-of-truth repository.

## Skillsets

Skillsets are lightweight manifests for repeatable project imports.

Example:

```yaml
name: labscript
description: Skills commonly used while working on the labscript suite.
skills:
  - skills/support/install-skill-spielman
  - skills/support/find-skills
  - skills/support/skill-creator-awesome
  - skills/engineering/narrow-patch
  - skills/engineering/code-quality-review
  - skills/engineering/architecture-deepening
```

The installer links each listed skill into the target project's `.agents/skills` directory. Codex natively follows symlinked skill folders.

## Development Workflow

1. Create or copy a skill skeleton from `templates/skill`.
2. Write concise trigger metadata in `SKILL.md`.
3. Move detailed knowledge into `references/`.
4. Move repeatable deterministic operations into `scripts/`.
5. Run validation:

```bash
scripts/validate-skills
```

6. Install into a real project and forward-test it on real tasks.

## Global Skills Policy

Keep global skills to a small set of durable meta-skills, such as:

- skill authoring
- skill review
- skill import/install

Project-specific behavior should usually be linked into `.agents/skills` in the working repo.
