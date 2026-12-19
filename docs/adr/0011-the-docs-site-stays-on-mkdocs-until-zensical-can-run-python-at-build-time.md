# The docs site stays on MkDocs until Zensical can run Python at build time

Material for MkDocs reaches end of life on May 5, 2027, and its build names Zensical, by the same
team, as its successor. Zensical reads the same `mkdocs.yml`. We built the site with Zensical
0.1.7 to see whether it can move (#99), checking the three things the site relies on:

1. **The hooks file** (`scripts/docs_hooks.py`): not run. Zensical lists `hooks` among the
   settings it does not support yet, and runs no MkDocs plugin it has not reimplemented
   ([migration](https://zensical.org/docs/compatibility/mkdocs/migration/),
   [plugins](https://zensical.org/docs/compatibility/mkdocs/plugins/)). The build finished in
   2 seconds with none of the site's examples run and no charts, and without the Glossary, the
   stylesheet, the Forms' thumbnails, the Explanation figures, the `/gallery/` redirect, and the
   Design decisions and Research sections of the nav. It reported no issues, though the home
   page links to the missing Glossary.
2. **markdown-exec:** Zensical reimplements it, and an `exec="1"` block ran in a test project.
   None of the site's own blocks ran, because they go through the hooks' `python` fence, which
   draws each chart on both backgrounds with its `check()` result.
3. **mkdocstrings:** works. The reference pages render with their signatures.

So the site stays on MkDocs with the Material theme, pinned as it is, until Zensical can run
Python code at build time: its "Module API for Python" is next on its
[roadmap](https://zensical.org/roadmap/), with no date. The strict MkDocs build stays the gate,
since Zensical's build checks less: it passed a broken link.

The alternative was to move now by taking the hooks apart: the examples as markdown-exec
blocks, the generated pages and images written by a script before the build, and the nav
listed by hand. That spreads one file's job over three mechanisms, loses the two sessions, one
per background, that each page's examples run in, and would be redone once Zensical can run a
module.

## Consequences

- Re-check when Zensical releases its module API for Python. If it has not shipped by March 1,
  2027, two months before Material's end of life, the site moves to Zensical by the alternative
  above and pays its cost: the examples draw one background per block, or the generated pages
  carry both.
- Versioned docs stay on mike (ADR 0010), tested with the site as it stands. A move to Zensical
  would need its fork of mike (github.com/squidfunk/mike), untested here.
