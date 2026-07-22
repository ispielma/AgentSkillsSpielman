---
name: bibliography
description: "Adds references and cleans or validates manuscript bibliographies."
metadata:
  uuid: "dc246bf8-1913-455f-80aa-445431d5dff7"
---

# bibliography

Maintain bibliography files and citation integrity for the active manuscript scope.

1. Ask whether the task is `add reference` or `clean/validate` if the user did not specify a mode.
2. If the user did not identify the target manuscript or bibliography, read `.agents/protocols/writing/manuscript_scope.md`. Work only on bibliography files referenced by that scope.
3. Resolve new references from identifiers or web search; confirm ambiguous matches before writing.
4. Rename keys only when the rename is safe. Update only manuscript files that cite the affected bibliography.
5. Report missing citations, orphaned entries, and ambiguous metadata. Delete orphaned entries only with explicit approval.
