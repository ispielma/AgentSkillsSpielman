---
name: shared-language
description: Build and sharpen a manuscript project's shared language. Use when the user wants to pin down technical terminology or common language, distinguish overloaded terms or symbols, or when another writing skill needs to maintain the shared language.
metadata:
  uuid: "c7ce3e43-2209-40b8-a4f9-51b36b24961f"
  modified-from: "https://github.com/mattpocock/skills/tree/9603c1cc8118d08bc1b3bf34cf714f62178dea3b/skills/engineering/domain-modeling"
---

# Shared Language

Actively build and sharpen the manuscript project's shared language as you discuss and revise it. This is the *active* discipline — challenging terms, inventing edge-case scenarios, and writing the glossary down the moment meanings crystallise. (Merely *reading* `AGENTS/SHARED_LANGUAGE.md` for vocabulary is not this skill — that's a one-line habit any writing skill can do. This skill is for when you're changing the shared language, not just consuming it.)

## File structure

Most manuscript projects have a single shared language:

```
/
├── AGENTS/
│   ├── SHARED_LANGUAGE.md
│   ├── RESULTS.md
│   └── VOICE.md
└── manuscript.tex
```

If an `AGENTS/SHARED_LANGUAGE-MAP.md` exists, the project has multiple manuscript contexts. The map points to where each one lives:

```
/
├── AGENTS/
│   ├── SHARED_LANGUAGE-MAP.md
│   ├── main/
│   │   └── SHARED_LANGUAGE.md
│   └── supplement/
│       └── SHARED_LANGUAGE.md
├── main.tex
└── supplement.tex
```

Create files lazily — only when you have something to write. If no `AGENTS/SHARED_LANGUAGE.md` exists, create one when the first term is resolved. If no `AGENTS/SHARED_LANGUAGE-MAP.md` exists, create it only when distinct manuscript contexts need distinct languages.

## During the session

### Challenge against the glossary

When the user uses a term that conflicts with the existing language in `AGENTS/SHARED_LANGUAGE.md`, call it out immediately. "Your glossary defines 'absorption' as the population lost by time $t_*$, but you seem to mean the infinite-time limit — which is it?"

### Sharpen fuzzy language

When the user uses vague or overloaded terms, propose a precise canonical term. "You're saying 'loss' — do you mean the loss rate, the lost population, or the absorption probability? Those are different things."

### Discuss concrete scenarios

When relationships between terms are being discussed, stress-test them with specific scenarios. Invent scenarios that probe edge cases and force the user to be precise about the boundaries between concepts.

### Cross-reference with the manuscript

When the user states what a term means, check whether the manuscript, equations, figures, and current project artifacts agree. If you find a contradiction, surface it: "The draft calls every decrease in norm 'absorption,' but you just reserved absorption for loss at the boundary — which is right?" Treat each source as evidence of what it says; authority follows its provenance, not its file type.

### Update SHARED_LANGUAGE.md inline

When a term is resolved, update `AGENTS/SHARED_LANGUAGE.md` right there. Don't batch these up — capture them as they happen. Use the format in [SHARED-LANGUAGE-FORMAT.md](./SHARED-LANGUAGE-FORMAT.md).

`AGENTS/SHARED_LANGUAGE.md` should be totally devoid of scientific results and prose-style guidance. Do not treat `AGENTS/SHARED_LANGUAGE.md` as a scientific summary, a scratch pad, or a repository for voice decisions. It is a glossary and nothing else.

### Leave terms unresolved sparingly

Only record an unresolved term when all three are true:

1. **Material to interpretation** — the distinction can change the scientific meaning
2. **Genuinely ambiguous** — multiple plausible meanings remain in the current discussion or sources
3. **Not safe to infer** — the user or an authoritative source must resolve it

If any of the three is missing, resolve the term or leave it out. Use the format in [SHARED-LANGUAGE-FORMAT.md](./SHARED-LANGUAGE-FORMAT.md).
