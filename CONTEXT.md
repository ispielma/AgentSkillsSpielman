# Context

AgentSkillsSpielman exists to support metacoding work: developing skills that improve future agent behavior.

The operating model is:

1. Author and maintain skills in this repository.
2. Keep `skills/` as category directories only; put support/meta skills under `skills/support/` and domain skills under directories such as `skills/engineering/` or `skills/productivity/`.
3. Define repeatable project bundles under `skillsets/`.
4. Copy selected skills into each working project's `.agents/skills` directory.
5. Keep global skill directories small and stable.

This repository intentionally separates human documentation from agent instructions:

- `README.md` explains the project to people.
- `AGENTS.md` tells coding agents how to work in the repo.
- Each `SKILL.md` tells future agents how to perform a specific class of work.
