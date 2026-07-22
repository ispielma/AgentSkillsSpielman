# Shared Language Protocol

`AGENTS/SHARED_LANGUAGE.md` records the paper project's canonical meanings for technical terms, overloaded ordinary words, symbols, aliases, and distinctions.

## Scope

1. Include only language whose interpretation is paper-specific or materially ambiguous.
2. Keep definitions concise. Do not turn the artifact into a textbook glossary, scientific summary, style guide, or changelog.
3. Put claims, evidence, mechanisms, and literature context in `AGENTS/RESULTS.md`; put prose voice in `AGENTS/VOICE.md`.
4. Prefer a small set of high-leverage distinctions over exhaustive term coverage.

## Authority

Authority follows provenance, not file type. There is no blanket rule that the current manuscript outranks agent artifacts.

1. `author-resolved`: normative until the author supersedes it. It may govern revision of a student draft.
2. `source-grounded`: supported by a cited equation, figure, manuscript definition, data source, or literature source; surface conflicts between sources.
3. `agent-inferred`: advisory and provisional until confirmed.

Mark an entry `settled` only when it is author-resolved or unambiguously supported by current, non-conflicting sources. Keep agent-inferred entries `provisional`.

A current author-resolved `AGENTS/SHARED_LANGUAGE.md`, `AGENTS/RESULTS.md`, or `AGENTS/VOICE.md` may be authoritative or co-equal with a draft. When provenance or currentness is unclear, surface the conflict instead of silently choosing a source.

## Use and ownership

1. Read `AGENTS/SHARED_LANGUAGE.md` when the active writing role declares this protocol.
2. Apply settled author-resolved language unless the user explicitly reopens it.
3. When a term is unclear or becomes resolved, use the `shared-language` skill to create or update the artifact. Other skills do not edit it directly. If that skill is not installed, report the needed update rather than silently losing or recording the resolution elsewhere.
4. The `reviewer` and `editor` may read shared language as domain knowledge, but must not read `AGENTS/RESULTS.md` or `AGENTS/VOICE.md`.
5. The manuscript remains evidence about what the draft currently says; a conflict with shared language is information to surface, not an automatic reason to overwrite either source.
