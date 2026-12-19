# The docs site stays on MkDocs until Zensical runs its hooks

Material for MkDocs reaches end of life on May 5, 2027, and its build names Zensical, by the same
team, as its successor. Zensical reads the same `mkdocs.yml`. We built the site with Zensical
0.1.7 to see whether it can move (#99), checking the three things the site relies on:

1. **The hooks file** (`scripts/docs_hooks.py`): not run. Zensical lists `hooks` among the
   settings it does not support yet, and runs no MkDocs plugin it has not reimplemented
   ([migration](https://zensical.org/docs/compatibility/mkdocs/migration/),
   [plugins](https://zensical.org/docs/compatibility/mkdocs/plugins/)). The build finished in
   2 seconds with no examples run and no charts, and without the Glossary, the stylesheet, the
   Forms' thumbnails, the Explanation figures, the old gallery's address and the Design decisions
   and Research sections of the nav. It reported no issues, though the home page links to the
   missing Glossary.
2. **markdown-exec:** works. Zensical reimplements it, and an `exec="1"` block ran in a test
   project. The site's blocks do not use it directly: they run through the hooks' `python`
   fence, which draws each chart on both backgrounds with its `check()` result.
3. **mkdocstrings:** works. The reference pages render with their signatures.

So the site stays on MkDocs with the Material theme, pinned as it is, and moves when Zensical
runs Python code at build time: its "Module API for Python" is next on its
[roadmap](https://zensical.org/roadmap/), with no date. Until then the strict build stays a gate,
since Zensical's build checks less: it passed a broken link.

The alternative was to move now by taking the hooks apart: the examples as markdown-exec
blocks, the generated pages and images written by a script before the build, and the nav
listed by hand. That spreads one file's job over three mechanisms, loses the two-background
sessions the examples run in, and would be redone once Zensical can run a module.

## Consequences

- Re-check when Zensical releases its module API for Python, and before May 5, 2027 at the
  latest. If the module API has not shipped by then, the site moves by the alternative above,
  since Material will no longer get fixes.
- Versioned docs (ADR 0010) use mike, which works with MkDocs as the site stands; Zensical
  keeps mike working through its own fork, so the plan holds either way.
