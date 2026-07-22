---
name: pi-revision
description: "Runs a whole-document or scoped manuscript markup review."
metadata:
  uuid: "378d5ae1-5938-4389-9f36-b473decd6ab4"
---

# pi-revision

Run a full-draft or bounded-scope markup review.

1. Use the user-requested scope. If the task is whole-document and `AGENTS/PI_STRUCTURE.md` exists, read it first as advisory critique.
2. Before adding or revising markup, read `.agents/protocols/writing/latex_markup.md`.
3. If a proposed change could alter scientific meaning, read `.agents/protocols/writing/scientific_critique.md` before acting.
4. If the manuscript scope is unclear, read `.agents/protocols/writing/manuscript_scope.md`.
5. If `AGENTS/RESULTS.md` exists or shared scientific context is needed, read `.agents/protocols/writing/results_contract.md`. Apply content according to provenance and trust state; surface unresolved material tension instead of choosing silently. If shared context is needed but missing, ask whether to refresh it via `colleague`.
6. If `AGENTS/SHARED_LANGUAGE.md` exists, or the pass encounters or resolves paper-specific ambiguous terminology, read `.agents/protocols/writing/shared_language.md`. Apply existing language and use `shared-language` for updates.
7. If present, use `AGENTS/VOICE.md` according to its provenance; author-derived guidance may govern revision of a student draft.
8. Keep the pass representative and reviewable. Do not update `AGENTS/RESULTS.md`.
