# coauthor eval

Check the proposed manuscript markup before the main agent finishes.

Report each item as pass/fail with a one-sentence reason. Do not edit files.

1. The edit target is bounded to the requested marker, paragraph, caption, or section.
2. Every `\edit[old]{new}` preserves unchanged surrounding text outside the macro.
3. Any sentence- or paragraph-scale `\edit` block is necessary because the whole sentence or paragraph was genuinely rewritten end to end.
4. Large edit blocks that contain mostly unchanged text are flagged as decomposable.
5. When the drafting-marker or layered-edit workflow applies, a commented `AGENT BASELINE` block is present during evaluation and is used as the starting-paragraph reference.
6. When existing author edit macros are present, they are treated as accepted draft text for evaluating the revised prose but are not protected from further revision.
7. When revising existing edit macros, new `old` arguments refer to the pre-edit baseline, not to already-proposed output text.
8. Scientific changes are either explicitly supported by local manuscript/figure evidence or left as bounded `\agent{...}` comments.
9. Questions, concerns, clarification requests, optional suggestions, and structural notes use `\agent{...}`, not `\edit` with an empty old argument.
10. Any `% AGENT HERE` marker present at handoff is preserved exactly.
11. When shared language applies, terminology follows settled author-resolved entries or a conflict is surfaced rather than silently normalized.
12. The markup is sparse enough for the author to review in one pass.
13. A document-level rollback check confirms that selecting every `old` argument, rejecting pure insertions, and rejecting deletions reproduces the starting source exactly; local inspection of individual macros is not sufficient.
