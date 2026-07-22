# Manuscript Scope Discovery

1. Infer the active manuscript scope by scanning for likely LaTeX entrypoints.
2. Follow `\input`, `\include`, bibliography declarations, and figure/include references to identify supporting sources.
3. Treat the manuscript sources, linked bibliographies, and directly referenced figure-generation sources as the relevant scope.
4. If one manuscript root is clearly primary, proceed.
5. If multiple plausible roots remain, ask the user which manuscript is active before document-level work.
