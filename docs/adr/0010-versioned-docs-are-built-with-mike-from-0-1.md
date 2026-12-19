# Versioned docs are built with mike from 0.1

Until gestalt 0.1 ships, the docs site has one version, built from `main` on every merge. From
0.1 on, the site keeps one copy per release, so a reader on 0.1 reads the docs for 0.1 while
`main` moves on. [mike](https://github.com/jimporter/mike) builds them: each release deploys its
own folder, `/0.1/`, `/0.2/` and so on, `/latest/` points at the newest release, the root
redirects to `/latest/`, and `/dev/` holds the docs for `main`, rebuilt on every merge as the
site is today. Material for MkDocs shows a version selector when `extra.version.provider`
is `mike`. Nothing versioned is built before 0.1.

mike builds the site with `mkdocs build`, so the hooks, the examples that run at build time and the
strict build are unchanged. It commits each version to a `gh-pages` branch instead of uploading one
build. The Pages workflow keeps "GitHub Actions" as the Pages source: on a merge it runs `mike
deploy --push dev`, on a release `mike deploy --push --update-aliases --alias-type=redirect
<version> latest`, then checks out `gh-pages` and uploads that tree as the Pages artifact. `main`
stays protected, since mike writes only to `gh-pages`.

The alternatives were one unversioned site, which tells a reader of an old release about options
it does not have, and a hand-made folder per release, which is mike's job done without its
aliases and redirects. mike costs a second branch that holds built HTML and a release step in the
Pages workflow.

## Consequences

- The 0.1 milestone in `docs/plan.md` sets mike up; until then nothing changes.
- A reader who lands on the root reads the latest release, not `main`; `/dev/` is one click away
  in the version selector.
- mike works with the site as it stands (#99, ADR 0011): in a scratch clone, `mike deploy 0.1
  latest` built `/0.1/` with its charts and generated files, and `mike set-default latest` wrote
  the root's redirect. mike makes an alias a symbolic link by default; the workflow deploys with
  `--alias-type=redirect`, so each page under `/latest/` redirects to its release and the
  Pages artifact holds no links.
