---
name: paper-template-style
description: "Checks a manuscript repository for layout and reproducibility hygiene problems."
metadata:
  uuid: "100a2827-1b1f-4308-80ae-35a6b8e8916c"
---

# paper-template-style

Check the repository for generic manuscript-package hygiene problems.

1. If the user did not identify the target manuscript or package, read `.agents/protocols/writing/manuscript_scope.md`. Use the resulting scope to identify relevant sources, bibliographies, figures, and build artifacts.
2. Check for path mismatches, machine-specific absolute paths, tracked junk, broken include chains, and bibliography/figure references that do not match the on-disk layout.
3. Classify findings as `error`, `warning`, or `info`.
4. Safe mechanical fixes are allowed only when they do not change scientific meaning and the user asked for cleanup; otherwise report the issue only.
