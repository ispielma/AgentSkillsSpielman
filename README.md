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
│   ├── writing/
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
├── protocols/
│   └── writing/
├── scripts/
│   └── manage-skills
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
│   └── spielman.yaml
├── scripts/
├── references/
└── assets/
```

Only `SKILL.md` is required by the public skill spec. In this repository, add `agents/spielman.yaml` for install/update metadata. Add `scripts/`, `references/`, and `assets/` only when they directly support the skill.

Every `SKILL.md` frontmatter must include `name`, `description`, and `metadata.uuid`. The UUID is the stable skill identity used when refreshing or updating copied skills across repositories.

Skills adapted from an upstream source may also include `metadata.modified-from`, using a revision-pinned URL to the upstream skill directory:

```yaml
metadata:
  uuid: "00000000-0000-4000-8000-000000000000"
  modified-from: "https://github.com/example/skills/tree/commit/skills/example"
```

Keep Spielman-specific copy rules in `agents/spielman.yaml`, not `SKILL.md` frontmatter.

Public skill-runtime fields may also appear at the top level of the frontmatter. For example, use `disable-model-invocation: true` for skills that should only run when explicitly invoked. Preserve these fields when adapting an upstream skill because they are part of its behavior.

## Shared Protocols

Use `protocols/` for shared reference files intentionally reused by a family of skills. For writing and manuscript workflows, put shared files under:

```text
protocols/writing/
```

Declare protocol dependencies in the skill's `agents/spielman.yaml`:

```yaml
schema: 1
requires:
  protocols:
    - writing/results_contract.md
exclude:
  - .DS_Store
  - __pycache__/**
  - "*.pyc"
```

The manager copies declared protocols into the target project under `.agents/protocols/` during `install`, `install-set`, and `refresh`. In `SKILL.md`, reference the installed project path directly, for example `.agents/protocols/writing/results_contract.md`.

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

Use project-local copied skills for most work. The canonical manager lives in:

```bash
skills/support/install-skill-spielman/scripts/manage-skills
```

The same manager is exposed from the repository root:

```bash
scripts/manage-skills
```

Install one or more skills:

```bash
scripts/manage-skills install --project /path/to/project tdd test-cleanup
```

Install one or more named bundles:

```bash
scripts/manage-skills install-set --project /path/to/project labscript
```

This keeps:

```text
~/.agents/skills/
```

small, while each project gets:

```text
project/.agents/skills/
```

with only the skills it actually needs. Installed skills are copied by default; use `scripts/manage-skills refresh` to update copied skills by matching `metadata.uuid`, or `--link` only for live development symlinks.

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

The manager copies each listed skill into the target project's `.agents/skills` directory.

## Development Workflow

1. Create or copy a skill skeleton from `templates/skill`.
2. Write concise trigger metadata in `SKILL.md`.
3. Move detailed knowledge into `references/`.
4. Move repeatable deterministic operations into `scripts/`.
5. Run validation:

```bash
scripts/manage-skills validate
```

6. Install into a real project and forward-test it on real tasks.

## Importing Project Skills

Pass explicit skill directories to import a project-local skill family into a repository category:

```bash
scripts/manage-skills grab --category writing \
  /path/to/project/.agents/skills/skill1 \
  /path/to/project/.agents/skills/skill2 \
  /path/to/project/.agents/skills/skill3
```

Multi-source grab imports missing UUIDs into each copied source skill, copies detected `.agents/protocols/*.md` references into `protocols/writing/`, rewrites copied `SKILL.md` references to `.agents/protocols/writing/...`, and validates only the touched skills.

## Global Skills Policy

Keep global skills to a small set of durable meta-skills, such as:

- skill authoring
- skill review
- skill import/install

Project-specific behavior should usually be copied into `.agents/skills` in the working repo, then refreshed from this source-of-truth repository by UUID when needed.
