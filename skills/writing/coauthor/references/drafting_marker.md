# Drafting-Marker and Layered-Edit Workflow

Use this workflow when the target contains `% AGENT HERE` or existing author edit macros.

1. Before changing the live paragraph, copy it exactly into a commented baseline immediately above it:

   ```tex
   % AGENT BASELINE START
   % <starting paragraph copied here exactly as found>
   % AGENT BASELINE END
   ```

2. Keep the baseline unchanged through revision and evaluation.
3. Read existing `\edit`, `\ibsedit`, and similar macros as accepted output when judging the current prose. They are not protected from further revision.
4. For a revised `\edit[old]{new}`, reconstruct `old` from the text before any edit macros were applied, using existing bracketed arguments and the baseline as evidence. Use `\edit{new}` only for a pure insertion or when an `old` argument would be invented.
5. Preserve `% AGENT HERE` exactly; it is a durable handoff marker.
6. Keep unresolved issues as author-facing `\agent{...}` comments. Remove the temporary baseline only after the eval passes.
