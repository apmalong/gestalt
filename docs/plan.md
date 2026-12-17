# Plan

Milestones in order. Each one becomes a spec issue, then tickets (AGENTS.md, "Development
workflow"). This file holds the order and scope only; tasks live in GitHub Issues.

0. **Bootstrap** (done): the package, a base data-ink theme, CI and branch protection.
1. **Palettes** (done, #2): categorical, sequential and diverging palettes, checked for contrast and
   color-vision deficiency; a gray for context (Ware, Brewer).
2. **Focus:** `focus()` draws chosen series in the highlight and the rest in gray, statically or on
   hover (Few); `bullet()` bullet graphs (Few); `sparkline()` word-sized lines (Tufte).
3. **Direct labels:** label lines at their ends instead of with a legend (Tufte, Few).
4. **Small multiples:** facet one chart over a field on shared scales (Tufte).
5. **Minimal forms:** slopegraphs, dot plots, range-frame axes (Tufte,
   Cleveland).
