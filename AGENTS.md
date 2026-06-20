# Agent Instructions

This repository is the source-of-truth workspace for Spielman custom agent skills.

## Core Rule

Develop skills here. Install selected skills into projects. Do not treat this repository as the global installed skills directory.

## Repository Model

- `skills/` contains category directories only. Use `skills/support/` for meta, installer, import, and discovery skills; use domain directories such as `engineering/` and `productivity/` for ordinary skills.
- `skillsets/` contains manifests for repeatable imports into working projects.
- `scripts/` contains repo-level tooling. The primary project installer is the `install-skill-spielman` skill's bundled shell scripts.
- `templates/` contains scaffolds for new skills.
- `tests/` is for validation fixtures and regression checks for skill tooling.

## Skill Authoring Rules

Use this shape for real skills:

```text
skills/<domain>/<skill-name>/
skills/support/<skill-name>/
├── SKILL.md
├── agents/openai.yaml
├── scripts/
├── references/
└── assets/
```

Only create optional directories when needed.

`SKILL.md` must:

- Start with YAML frontmatter.
- Include exactly the core trigger metadata: `name` and `description`.
- Keep instructions concise.
- Link directly to any reference files that should be loaded conditionally.

Do not put large domain references, long examples, or project history into `SKILL.md`. Put those in `references/`.

## Import Workflow

Prefer project-local symlink installation through the installer skill:

```bash
skills/support/install-skill-spielman/scripts/install-skillsets --project /path/to/project <name>
```

This creates symlinks in:

```text
/path/to/project/.agents/skills/
```

Use direct skill install for one-off imports:

```bash
skills/support/install-skill-spielman/scripts/install-skills --project /path/to/project <skill-name>
skills/support/install-skill-spielman/scripts/install-skills --project /path/to/project skills/<domain>/<skill-name>
```

## Validation

Before considering a skill ready:

```bash
scripts/validate-skills
```

Then forward-test the skill by installing it into a real project and using it on a realistic task.

## Editing Discipline

- Keep changes scoped to the skill or script being modified.
- Preserve user-authored content.
- Avoid unrelated refactors.
- Prefer small, specific helpers over broad frameworks.
- Keep generated, linked, or copied project-local installed skills out of this source repository unless they are intentional fixtures.

## Global Skills Policy

The user's global skill directories should stay lean. Do not recommend copying every skill here into `~/.agents/skills` or `~/.codex/skills`. Import only the skills needed for the active project.
