# gestalt

A Python package for building data visualizations with [Altair](https://altair-viz.github.io/) (Vega-Lite). Its defaults follow the work of Edward Tufte, Stephen Few, Colin Ware and others in the field.

## Principles

- **Show the data** (Tufte). Spend ink on data and remove what does not carry information: chart frames, heavy gridlines, tick marks, decoration.
- **Make comparisons easy** (Few, Cleveland & McGill). Use position on a common scale wherever you can. Prefer it to length, angle, area and color, in that order.
- **Use preattentive attributes on purpose** (Ware). Color, size and contrast pull the eye before anything is read, so use them only for meaning. Draw context in gray and give the data that matters a strong color.
- **Label directly.** Put a label next to its line instead of sending the reader to a legend.
- **Small multiples beat busy charts** (Tufte). Draw the same chart once per group, on shared scales.

## Usage

```python
import altair as alt
import gestalt

gestalt.use_theme()

alt.Chart(df).mark_line().encode(x="date:T", y="value:Q")
```

## Palettes

Every palette gestalt ships passes `gestalt.check` (ADR 0001):
- **Contrast:** at least 3:1 against its background.
- **Color-blind separation:** every pair of categorical colors stays apart by CIEDE2000 ΔE ≥ 10 under simulated protanopia, deuteranopia and tritanopia.

| Palette | Kind | Background | Source | License |
|---|---|---|---|---|
| `palettes.categorical()` | categorical | light | Okabe & Ito (2008): blue, vermillion, green, purple, black | none needed: published color values |

`palettes.CONTEXT_GRAY` (`#8c8c8c`) is for everything not in focus. `palettes.highlight()` is the color for the data in focus. When a chart has more categories than its palette has colors, Vega starts reusing colors; highlight the series that matters and draw the rest in gray instead.

Check your own palette:

```python
from gestalt import check
from gestalt.palettes import Palette

mine = Palette(
    "mine", "categorical", ("#1f77b4", "#ff7f0e", "#2ca02c"), "light", "matplotlib tab10"
)
for problem in check(mine):
    print(problem.rule, problem.colors, round(problem.measured, 1), problem.vision)
# contrast ('#ff7f0e',) 2.5 None
# color-blind separation ('#ff7f0e', '#2ca02c') 2.5 protan
```

## Development

```sh
uv sync
uv run pytest
uv run ruff check --no-cache . && uv run ruff format --check .
uv run mypy src
```
