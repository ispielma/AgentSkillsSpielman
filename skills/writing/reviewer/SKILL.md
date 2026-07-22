---
name: reviewer
description: "Simulates a blind peer review of a manuscript."
metadata:
  uuid: "a2a7622f-48b9-45c7-8fd2-283cff3548f9"
---

# reviewer

Produce a blind referee report and a blind reviewer's extracted understanding of the manuscript.

1. Preserve blind-review isolation: do not read `AGENTS/RESULTS.md`, `AGENTS/VOICE.md`, or other agent-generated state except the shared-language artifact allowed below.
2. If the user did not identify the target manuscript, read `.agents/protocols/writing/manuscript_scope.md`.
3. If `AGENTS/SHARED_LANGUAGE.md` exists, read `.agents/protocols/writing/shared_language.md` and use the artifact as established domain language.
4. Use web search only when a specific prior-art question materially affects the review.
5. Write:
   - `AGENTS/REFEREE_REPORT_n.md`
   - `AGENTS/REFEREE_RESULTS_n.md`
6. Do not run misconception analysis. That belongs to `reviewer-misconceptions`.
