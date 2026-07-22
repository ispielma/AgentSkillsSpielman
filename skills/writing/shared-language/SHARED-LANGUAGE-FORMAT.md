# SHARED_LANGUAGE.md Format

## Structure

```md
# Shared Language

{One or two sentence description of which manuscript this language applies to.}

## Language

**Absorption**:
The probability lost through the absorbing boundary by the specified observation time.
_Distinguish from_: Microscopic loss rate, decrease in norm
_Authority_: Author-resolved
_Basis_: Author discussion
_Status_: Settled

**Loss rate**:
The coefficient controlling the local non-Hermitian loss term.
_Avoid_: Absorption rate
_Authority_: Source-grounded
_Basis_: Equation 3
_Status_: Settled

**Disorder realization**:
A single sample drawn from the stated disorder distribution.
_Avoid_: Configuration, instance
_Authority_: Author-resolved
_Basis_: Author discussion
_Status_: Settled
```

## Rules

- **Be opinionated.** When multiple words exist for the same concept, pick the best one and list the others under `_Avoid_`. When nearby concepts must remain distinct, list them under `_Distinguish from_`.
- **Keep definitions tight.** One or two sentences max. Define what the term IS, not the paper's result about it.
- **Only include terms specific to this manuscript's context.** General scientific concepts (probability, symmetry, localization) don't belong unless the manuscript uses them in a special or materially ambiguous way. Before adding a term, ask: is this usage specific to this manuscript, or ordinary field language? Only the former belongs.
- **Record authority only as needed.** Use `Author-resolved`, `Source-grounded`, or `Agent-inferred`, and cite a compact basis. Mark an entry `Settled` only when it is author-resolved or unambiguously supported by current, non-conflicting sources. Agent-inferred entries remain `Provisional`; conflicting sources remain `Unresolved`.
- **Make unresolved questions precise.** For an `Unresolved` entry, state the competing meanings and add `_Resolution needed_:` with the exact question the author or source must answer.
- **Group terms under subheadings** when natural clusters emerge. If all terms belong to a single cohesive area, a flat list is fine.

## Single vs multi-context projects

**Single context (most projects):** One `AGENTS/SHARED_LANGUAGE.md` at the project root.

**Multiple contexts:** An `AGENTS/SHARED_LANGUAGE-MAP.md` lists the manuscript contexts, where their glossaries live, and how they relate to each other:

```md
# Shared Language Map

## Contexts

- [Main text](./main/SHARED_LANGUAGE.md) — canonical language for the main manuscript
- [Supplement](./supplement/SHARED_LANGUAGE.md) — additional terms used only in the supplement

## Relationships

- **Main text → Supplement**: Main-text definitions apply unless the supplement explicitly refines them
- **Supplement → Main text**: Supplement-only notation must not silently redefine main-text notation
```

The skill infers which structure applies:

- If `AGENTS/SHARED_LANGUAGE-MAP.md` exists, read it to find contexts
- If only `AGENTS/SHARED_LANGUAGE.md` exists, use the single context
- If neither exists, create `AGENTS/SHARED_LANGUAGE.md` lazily when the first term is resolved

When multiple contexts exist, infer which one the current topic relates to. If unclear, ask.
