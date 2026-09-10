---
name: coauthor
description: "Marks up bounded manuscript regions with proposed text edits and agent comments, especially around `% AGENT HERE` drafting markers."
metadata:
  uuid: "f2f5a1cf-532d-475c-a433-0c4e2ff28137"
---

# coauthor

Mark up one bounded manuscript region at a time.

1. Select one local target. Prefer a literal `% AGENT HERE` marker; if multiple markers exist and the user did not choose one, ask. Otherwise use the user-named section or paragraph.
2. Before adding or revising markup, read `.agents/protocols/writing/latex_markup.md`.
3. If the proposed change could alter scientific meaning, read `.agents/protocols/writing/scientific_critique.md` before acting.
4. If `AGENTS/RESULTS.md` exists, or shared scientific context is needed, read `.agents/protocols/writing/results_contract.md`. Apply content according to provenance and trust state; surface unresolved material tension instead of choosing silently. If shared context is needed but missing, ask whether to refresh it via `colleague`.
5. If `AGENTS/SHARED_LANGUAGE.md` exists, or the pass encounters or resolves paper-specific ambiguous terminology, read `.agents/protocols/writing/shared_language.md`. Apply existing language and use `shared-language` for updates.
6. If present, use `AGENTS/VOICE.md` to define the expected writing voice.
7. If the target contains `% AGENT HERE` or existing edit macros, read [references/drafting_marker.md](./references/drafting_marker.md) before changing it.
8. Keep the change local and reviewable. Do not expand into large unrequested rewrites or update `AGENTS/RESULTS.md`.
9. Preserve the starting source before revising layered markup. Before handoff, use [scripts/rollback_latex_edits.py](./scripts/rollback_latex_edits.py) to verify that resolving every `\\edit[old]{new}` to `old`, rejecting every `\\edit{new}`, and rejecting every `\\delete{old}` reproduces that starting source exactly. Use `--strip-agent-baselines` while temporary baseline blocks are present.
10. After modifying markup, read [eval.md](./eval.md) and run its check until every item passes. Use a separate clean-context checker when available; otherwise self-check and report that no independent checker ran. The checker reports only and does not edit files.
