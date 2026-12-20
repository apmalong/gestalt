# Agent instructions

gestalt is a Python package that builds Altair / Vega-Lite charts whose defaults follow the
visualization research of Tufte, Few, Ware and Cleveland & McGill. The README's "Principles"
section is the design brief: every default the package sets serves one of those principles.

## Engineering rules
- Python 3.12+, typed code (`mypy --strict`), `pytest`, `ruff`.
- The public API is Forms: a Form takes a DataFrame and field names and returns an ordinary
  Altair chart that passes `check()` (ADR 0006), so a user can keep composing it with Altair.
- A design default cites its source (author and work) in the docstring of the code that sets it.
- Keep the public API simple: every argument, option and rule is cognitive load on the user.
  Prefer a fixed default to a parameter, and read what the chart already says (such as the field
  on its color) instead of asking for it again. Refuse unsupported input with one consistent
  rule, stated in the error message; out of scope stays out of scope, with no "later".
- Test a chart through its Vega-Lite spec (`chart.to_dict()`); render it with `vl_convert`
  when the test is about the output a reader sees.

## Development workflow
All development follows Matt Pocock's engineering skills (`mattpocock-skills` plugin). Tasks live
only in GitHub Issues (`docs/agents/issue-tracker.md`, labels in `docs/agents/triage-labels.md`).
1. **Design** (when terms, scope or architecture change): `grilling`, then `domain-modeling` to
   record terms in `GLOSSARY.md` and decisions in `docs/adr/` (`docs/agents/domain.md`).
2. **Spec:** one spec issue per milestone in `docs/plan.md`, labeled `ready-for-agent`, with test
   seams agreed with the owner.
3. **Tickets:** tracer-bullet vertical slices as sub-issues of the spec, with native blocked-by
   links and `ready-for-agent`. Work the frontier: tickets whose blockers are all closed.
4. **Build:** one branch and one PR per ticket; `tdd` at the agreed seams; run the gates below,
   then `code-review` against `main`.
5. **Pull request:** body from the `pr` skill. Close each ticket with its own keyword:
   "Closes #A, closes #B". `main` is protected (PR plus the `quality` check, admins included);
   the owner merges. One PR open at a time.

## Gates
Run from the repo root; CI runs the same commands in the `quality` job.
```sh
uv run ruff check --no-cache .
uv run ruff format --check .
uv run mypy src tests scripts
uv run pytest
uv run mkdocs build --strict
```
On Windows, call `.venv/Scripts/python.exe -m pytest` directly: a timeout around `uv run`
orphans pytest and hangs. pytest runs in parallel on every core (pytest-xdist, set in
`pyproject.toml`); tests that share a module-scoped fixture, such as the site build in
`tests/test_site.py`, carry one `xdist_group` so it is built once. The strict docs build runs
every example on the site (`mkdocs.yml`, `scripts/docs_hooks.py`) and fails on a broken link or
a failing example.
