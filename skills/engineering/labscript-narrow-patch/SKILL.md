---
name: labscript-narrow-patch
description: Add or extend features in labscript or the labscript suite with compact, readable patches. Use when the user wants a behavioral change or new feature and the right approach is to find the narrowest existing behavior path, substitute a mechanism inside it, and avoid structural refactors or adjacent cleanup unless explicitly requested.
---

# Labscript Narrow Patch

Implement labscript-suite feature changes by editing the smallest existing behavior path that already performs the operation being changed.

## Workflow

1. Inspect the touched function, enclosing class, module, and direct call path before proposing edits.
2. Identify the narrowest existing behavior path that already creates the behavior being changed.
3. Prefer mechanism substitution inside that path over new helpers, new abstractions, API changes, or call-path rewrites.
4. Declare a patch budget before editing:
   - expected files touched
   - expected new helpers
   - whether any internal API change is actually needed
5. If the patch grows beyond that budget, stop and prove why the smaller approach fails before expanding scope.
6. Do not add adjacent hardening, cleanup, renaming, formatting churn, or speculative refactors unless they block the requested change or the user explicitly asked for them.

## Edit Surface

- Start at the line where the old behavior happens now.
- Reuse the nearest existing abstraction first:
  1. same function
  2. same class
  3. same module
  4. direct call path
  5. shared `labscript-utils` helper only when the behavior is truly shared
- When multiple edit sites seem plausible, compare them briefly and choose the one with the fewest moving parts.
- Touch an extra file only if the first chosen path cannot cleanly carry the feature.

## Subagents

- Default to no subagents.
- Use a focused implementation subagent only when multiple edit surfaces are plausible and an independent comparison will help keep the patch small.
- Use an independent verification subagent after drafting the patch when the change is subtle, cross-repo, or easy to overbuild.
- Keep subagent scope narrow and task-local.
- Do not give subagents redesign authority; use them to compare candidates or review the final diff.

## Final Checks

- Ask:
  - Can this be done by changing an existing operation instead of adding a new path?
  - Did I touch any file outside the original narrow edit surface? If yes, why?
  - Did I add any helper used only once that could be avoided?
  - Did I solve any adjacent problem the user did not ask for?
- Verify with the smallest meaningful test or inspection that proves the changed path.
- If the final patch is not obviously compact, explain why the smallest viable local edit was insufficient.
