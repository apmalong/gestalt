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

## Development

```sh
uv sync
uv run pytest
uv run ruff check --no-cache . && uv run ruff format --check .
uv run mypy src
```
