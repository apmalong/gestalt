# gestalt

Charts whose defaults follow the research on how people read them. gestalt builds [Altair](https://altair-viz.github.io/) (Vega-Lite) charts after the work of Edward Tufte, Stephen Few, Colin Ware, Cleveland & McGill and others: say what chart you want, and a gestalt Form builds it from your DataFrame, checks it, and returns an ordinary Altair chart. The `gestalt` command line does the same from a shell, one Command per step, joined by pipes.

**[Documentation](https://apmalong.github.io/gestalt/)**: a tutorial, how-to guides, a reference page for each Form with its chart drawn live, one for the command line, and the reasons behind every default.

## Principles

- **Show the data** (Tufte). Spend ink on data and remove what does not carry information: chart frames, heavy gridlines, tick marks, decoration.
- **Make comparisons easy** (Few, Cleveland & McGill). Use position on a common scale wherever you can. Prefer it to length, angle, area and color, in that order.
- **Use preattentive attributes on purpose** (Ware). Color, size and contrast pull the eye before anything is read, so use them only for meaning. Draw context in gray and give the data that matters a strong color.
- **Label directly.** Put a label next to its line instead of sending the reader to a legend.
- **Small multiples beat busy charts** (Tufte). Draw the same chart once per group, on shared scales.

## Install

gestalt needs Python 3.12 or newer. Install it from GitHub:

```sh
pip install git+https://github.com/apmalong/gestalt
```

The `gestalt` command reads Parquet tables with pyarrow. To install it as well:

```sh
pip install "gestalt[parquet] @ git+https://github.com/apmalong/gestalt"
```

## A first chart

```python
import gestalt

gestalt.use_theme()  # or use_theme(dark=True) for a dark background
gestalt.lines(df, x="month", y="sales", series="region")
```

Each Form (`lines`, `bars`, `dots`, `scatter`, `slope`, `histogram` and `bullet`) takes a pandas DataFrame and the names of its columns. Before it returns, it draws the chart and runs `check()` on it at a phone's and a desktop's width. When the data defeats it, it draws a Fallback that passes and says why with a `FallbackWarning`, or refuses with a `GestaltError`.

`gestalt.dashboard(trend, latest, title="Sales")` shows several Forms together as one chart, most important first, and checks the whole.

The same chart under Altair's default theme and under gestalt's:

| Altair default | gestalt |
|---|---|
| ![A line chart of five regions in Altair's default theme, with a chart frame, gridlines and Vega's default colors](docs/images/before.png) | ![The same chart in gestalt's theme: no frame or gridlines, gray axes, and Okabe–Ito colors](docs/images/after.png) |

The [tutorial](https://apmalong.github.io/gestalt/tutorials/first-chart/) builds this chart step by step. The [reference](https://apmalong.github.io/gestalt/reference/lines/) has a page for each Form, and Explanation covers the [palettes](https://apmalong.github.io/gestalt/explanation/color/), the [layout check](https://apmalong.github.io/gestalt/explanation/layout-check/) and the [design decisions](https://apmalong.github.io/gestalt/explanation/).

gestalt's diverging palettes come from ColorBrewer, under the Apache License 2.0: see `THIRD_PARTY_NOTICES.md`.

## From the command line

Each Form is also a Command. It reads a table (CSV, JSON or Parquet) from a file or stdin and writes a Spec, the chart as Vega-Lite JSON, to stdout. `gestalt check` passes a Spec through if it follows the layout rules, and `gestalt render` turns it into an SVG, PNG, PDF or HTML file:

```sh
gestalt lines --x month --y sales --series region < sales.csv \
  | gestalt check | gestalt render svg > chart.svg
```

`gestalt dashboard` arranges Specs, given as files or one per line on stdin, into one Dashboard, most important first.

A refusal goes to stderr with exit code 1, the same message the Python API gives. [Build a chart in a pipeline](https://apmalong.github.io/gestalt/how-to/pipeline/) walks through it, and the [command line reference](https://apmalong.github.io/gestalt/reference/cli/) lists every Command and flag.

## Status

gestalt is in development and not yet on PyPI. Done: seven Forms, the theme for light and dark backgrounds, `check()`, the docs site, the command line, dashboards that arrange several Forms by importance into one checked Spec ([ADR 0013](docs/adr/0013-dashboards-are-one-spec-that-gestalt-arranges-from-forms.md)), and banking, a warning when a line chart is drawn too tall for its slopes. In progress: exploratory testing, then a 0.1 release. [`docs/plan.md`](docs/plan.md) holds the order and scope.

## Development

```sh
uv sync
uv run pytest
uv run ruff check --no-cache . && uv run ruff format --check .
uv run mypy src tests scripts
uv run mkdocs build --strict
```

`uv run mkdocs serve` serves the docs site locally; every example on it runs at build time. Re-render the two images above with `python scripts/docs_examples.py docs/images` after a change to the theme. On Windows, run the tests with `.venv/Scripts/python.exe -m pytest`: a timeout around `uv run` can leave pytest hanging. `AGENTS.md` describes the workflow.
