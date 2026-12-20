# Plan

Milestones in order. Each one becomes a spec issue, then tickets (AGENTS.md, "Development
workflow"). This file holds the order and scope only; tasks live in GitHub Issues.

0. **Bootstrap** (done): the package, a base data-ink theme, CI and branch protection.
1. **Palettes** (done, #2): categorical, sequential and diverging palettes, checked for contrast and
   color-vision deficiency; a gray for context (Ware, Brewer).
2. **Focus** (done, #14): `focus()` draws chosen series in the highlight and the rest in gray,
   statically or on hover (Few); `bullet()` bullet graphs (Few); `sparkline()` word-sized lines
   (Tufte).
3. **Layout check** (done, #30): `check()` also measures a chart, at one or more widths: no label overlaps a
   label or mark, each label sits at least 1.5x closer to its own mark than to any other, facet
   panels align, and the gutter between panels is at least 1.5x the spacing inside one (Gestalt
   proximity; ADR 0004). A 4 / 8 / 16 / 32px spacing scale in the theme, and every gallery chart
   passes at 390 and 1280px.
4. **Direct labels** (done, #41): label lines at their ends instead of with a legend (Tufte, Few,
   Wilke); where a legend stays, its order matches the line ends (Huestegge & Philipp).
5. **Forms engine and lines** (done, #51): each Form takes a DataFrame and field names, plans the
   encodings from the column types, draws the chart, corrects what it can, verifies it with
   `check()` at 390 and 1280px, and falls back with a `FallbackWarning` when the data defeats it
   (ADR 0006). `lines(data, x, y, series=None, highlight=None, title=None)` names its lines at their
   ends and orders any legend by the line ends. `label()` and `focus()` are folded into the Forms
   and removed; `sparkline` and `bullet` take the shared call shape. Each Form embeds its theme.
6. **Small multiples** (done, #59): `lines(..., small_multiples=True)`: one compact row per series on
   shared scales (Tufte), replacing `sparkline()` (ADR 0007), with `highlight=` coloring rows in
   Focus. `check()` gains shared scales and a 24px minimum panel height (Heer, Kong & Agrawala).
   It gives `lines` its Fallback for too many series. Later Forms take the same option.
7. **Magnitudes** (done, #69): `bars` (zero-based, sorted by value; Cleveland & McGill, Few) and `dots`
   (Cleveland's dot plot, with several series as one dot each per row). Names go on y and time
   on x (ADR 0008). `highlight=` names what color tells apart, and `small_multiples=True` splits
   by series.

   **Gallery redesign** (done, #76), before milestone 8: the gallery reads as a documentation
   site, with a sidebar in four parts (Start, Forms, Color, Layout check), each chart shown once
   under a light/dark toggle, and each Form example as the one line of code that draws it.
8. **Minimal forms** (done, #83): `scatter` (open circles, a range frame on both axes), `slope` (Tufte's
   slopegraph: two points, each series named with its value at both ends, no axes) and
   `histogram` (Freedman–Diaconis bins, a range frame on x). `check()` gains the range frame
   (ADR 0009).
9. **Docs site** (done, #91): a documentation site for people who use gestalt, in Diátaxis's four
   sections (tutorials, how-to guides, reference, explanation), built by MkDocs with the Material
   theme. Every example on the site runs at build time and draws its chart live on light and dark;
   each Form's reference page carries its chart and `check()` result. It replaces the single-page
   gallery and the README's per-Form sections. `mkdocs build --strict` is a gate.
10. **API usability and the CLI** (done, #108): Forms that read and refuse by one rule, with every
   parameter after `x` and `y` keyword-only; and a `gestalt` command line of single-purpose
   Commands that pass Specs through pipes, which a shell or a service can call at any step
   (ADR 0012).
11. **Composition and dashboards:** several charts together, side by side, overlaid or nested
   (Munzner), placed by importance (Few), up to dashboards built with the API and the CLI whose
   every part holds to the principles; combining Forms through a gestalt function that lifts each
   part's theme to the top and checks the whole (#104, ADR 0012); aspect ratio compared with arc-length
   banking, as a warning (Talbot et al.). Starts with its own design session, which decides
   enclosure. Panels of different sizes still fail panel alignment (ADR 0004).
12. **Release 0.1:** choose a distribution name, since `gestalt` is taken on PyPI by an
   unrelated project (the import name stays `gestalt`), and publish gestalt under it; the
   tutorial and the README install it by that name. The docs site becomes versioned with mike:
   `/0.1/`, `/latest/` and `/dev/`, the root redirecting to `/latest/` (ADR 0010). Its generator
   follows ADR 0011.

Out of scope: pie and donut charts, stacked areas, dual axes, 3D, maps, treemaps, and Focus that
follows the reader's pointer.

Research behind milestones 3-11: `docs/research/layout.md`. From milestone 3 on, each ticket's PR
shows the `check()` result of what it adds; from milestone 9 on, a Form's example goes on its
reference page on the docs site (`docs/reference/`), where it runs at build time.
