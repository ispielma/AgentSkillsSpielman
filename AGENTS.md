# Agent Instructions

This repository is the source-of-truth workspace for Spielman custom agent skills.

## Core Rule

Develop skills here. Install selected skills into projects. Do not treat this repository as the global installed skills directory.

## Repository Model

- `skills/` contains category directories only. Use `skills/support/` for meta, installer, import, and discovery skills; use domain directories such as `engineering/`, `productivity/`, and `writing/` for ordinary skills.
- `skillsets/` contains manifests for repeatable imports into working projects.
- `protocols/` contains shared reference protocols reused by skill families. Use `protocols/writing/` for writing and manuscript protocols.
- `scripts/` contains repo-level tooling. The primary project installer is the `install-skill-spielman` skill's bundled shell scripts.
- `templates/` contains scaffolds for new skills.
- `tests/` is for validation fixtures and regression checks for skill tooling.

## Skill Authoring Rules

Use this shape for real skills:

```text
skills/<domain>/<skill-name>/
skills/support/<skill-name>/
├── SKILL.md
├── agents/spielman.yaml
├── scripts/
├── references/
└── assets/
```

Create `agents/spielman.yaml` for every skill. Only create `scripts/`, `references/`, and `assets/` when needed.

`SKILL.md` must:

- Start with YAML frontmatter.
- Include the repo-required frontmatter fields: `name`, `description`, and `metadata.uuid`.
- Use `metadata.modified-from` when the skill is an adapted version of an upstream skill. Set it to a revision-pinned URL for the upstream skill directory.
- Preserve applicable skill-runtime fields such as `disable-model-invocation` when importing or adapting an upstream skill.
- Keep instructions concise.
- Link directly to any reference files that should be loaded conditionally.

Do not put large domain references, long examples, project history, or Spielman installer policy into `SKILL.md`. Put domain references in `references/` and installer policy in `agents/spielman.yaml`.

For cross-skill shared information, prefer a protocol file under `protocols/<domain>/` and declare it from each dependent skill's `agents/spielman.yaml`:

```yaml
requires:
  protocols:
    - writing/results_contract.md
```

Reference installed protocols from `SKILL.md` as `.agents/protocols/<domain>/<file>`.

## Import Workflow

Prefer project-local copied-skill installation through the manager:

```bash
scripts/manage-skills install-set --project /path/to/project <name>
```

This copies skills into:

```text
/path/to/project/.agents/skills/
```

Use direct skill install for one-off imports:

```bash
scripts/manage-skills install --project /path/to/project <skill-name>
scripts/manage-skills install --project /path/to/project skills/<domain>/<skill-name>
```

## Validation

Before considering a skill ready:

```bash
scripts/manage-skills validate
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
