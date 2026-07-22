---
name: pi-structure
description: "Reviews a manuscript end-to-end for structure, argument flow, and clarification points."
metadata:
  uuid: "9e8cfef9-1109-4340-9b74-857bf6e27778"
---

# pi-structure

Review the active manuscript scope end-to-end and describe the scientific argument it makes.

1. Read `.agents/protocols/writing/scientific_critique.md` before evaluating the argument.
2. If the user did not identify the target manuscript, read `.agents/protocols/writing/manuscript_scope.md`.
3. If `AGENTS/RESULTS.md` exists, read `.agents/protocols/writing/results_contract.md` and use the artifact according to provenance and trust state. Otherwise continue with a manuscript-only review and note that limitation.
4. Write `AGENTS/PI_STRUCTURE.md` with three sections:
   - internal structural weaknesses in the draft
   - tensions between the draft and `AGENTS/RESULTS.md`
   - author clarification points
5. Do not edit manuscript source.
6. If `AGENTS/SHARED_LANGUAGE.md` exists, or author discussion encounters or resolves paper-specific ambiguous terminology, read `.agents/protocols/writing/shared_language.md`. Apply existing language and use `shared-language` for updates.
