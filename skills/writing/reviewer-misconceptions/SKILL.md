---
name: reviewer-misconceptions
description: "Compares a blind reviewer's understanding against the manuscript working model."
metadata:
  uuid: "6e4c0454-666b-4725-a5f4-e12ef1a00f39"
---

# reviewer-misconceptions

Compare a blind reviewer's extracted understanding against the manuscript working model.

1. Use the latest matching referee artifacts unless the user specifies a review round.
2. If `AGENTS/RESULTS.md` is missing, stop and ask whether to refresh it via `colleague`.
3. Once `AGENTS/RESULTS.md` is available, read `.agents/protocols/writing/results_contract.md` and apply its provenance and trust-state rules. If the artifact is stale, state that limitation.
4. If `AGENTS/SHARED_LANGUAGE.md` exists, read `.agents/protocols/writing/shared_language.md` and identify terminology-driven misconceptions separately from disagreements about claims or evidence.
5. Write `AGENTS/REFEREE_MISCONCEPTIONS_n.md`.
