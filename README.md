# gestalt

A Python package for building data visualizations with [Altair](https://altair-viz.github.io/) (Vega-Lite). Its defaults follow the work of Edward Tufte, Stephen Few, Colin Ware and others in the field.

## Principles

- **Show the data** (Tufte). Spend ink on data and remove what does not carry information: chart frames, heavy gridlines, tick marks, decoration.
- **Make comparisons easy** (Few, Cleveland & McGill). Use position on a common scale wherever you can. Prefer it to length, angle, area and color, in that order.
- **Use preattentive attributes on purpose** (Ware). Color, size and contrast pull the eye before anything is read, so use them only for meaning. Draw context in gray and give the data that matters a strong color.
- **Label directly.** Put a label next to its line instead of sending the reader to a legend.
- **Small multiples beat busy charts** (Tufte). Draw the same chart once per group, on shared scales.

## Usage

Say what chart you want; gestalt builds it from the data, checks it and returns an ordinary Altair chart:

```python
import gestalt

gestalt.use_theme()  # or use_theme(dark=True) for a dark background

gestalt.lines(df, x="month", y="sales", series="region")
```

Each Form (`lines` so far) takes a pandas DataFrame and the names of its columns. Field types come from the column types, axis titles from the column names, and each row is one point, so aggregate first. Before it returns, a Form draws the chart (with `vl-convert-python`) and runs `check()` on it at 390 and 1280px. When the data defeats the Form, it draws a Fallback that passes and warns with a `gestalt.FallbackWarning` saying why; when nothing passes, it raises `ValueError` with the same reason (ADR 0006). The chart carries its theme, so it looks the same in a notebook, a saved file or a web page. Edit the result with Altair as you like, but `check()` it again: gestalt only vouches for what a Form returns.

## Focus

Draw the series that matter in the highlight color and the rest in context gray (Few):

```python
import altair as alt
import gestalt

gestalt.use_theme()
lines = alt.Chart(df).mark_line().encode(x="month:T", y="sales:Q", color="region:N")
gestalt.focus(lines, "region", "East")
```

`focus()` returns an ordinary Altair layered chart. The other series are drawn first, in gray, and the focus is drawn on top, so no gray mark covers it (ADR 0003). Focus lines are 2.5px against 1.5px for the gray ones; points and bars keep their size.

Pass a list to focus several series: `gestalt.focus(lines, "region", ["East", "North"])`. They take the categorical palette's colors in the order given, so you can focus at most five series on light and six on dark.

Pass `on="hover"` to let the reader choose: the series under the pointer (the nearest one, for lines) is drawn on top in the highlight and every other series in gray. On a touch screen a tap does the same, and the focus stays until another series is tapped. Before the pointer arrives, and after it leaves, the chart shows the `values` you gave in focus, or with no `values` every series in its own categorical color: `gestalt.focus(lines, "region", on="hover")`. The legend fades while a series is hovered, since it names the starting colors.

`focus()` takes one line, point or bar chart. Areas, and layered or faceted charts, raise `ValueError`: layer or facet the result instead. So do bars that Vega-Lite stacks, since a gray segment would hide what the colored one is read against. `focus()` compiles the chart to find out (with `vl-convert-python`), so it catches every stack Vega-Lite makes, including several data rows that share one bar. Aggregate those rows, or pass `stack=None` on the quantitative axis. Grouped bars (`xOffset`) are accepted.

## Lines

Change over time, each line named where it ends instead of in a legend, so the reader never looks away from the data (Wilke, *Fundamentals of Data Visualization*, 2019, ch. 20):

```python
gestalt.lines(df, x="month", y="sales", series="region", title="Sales by region")
```

- **Colors:** each series takes the next categorical color in the order the lines end, top to bottom (gestalt's own choice, so a fallback legend runs in palette order). More series than the palette has colors (five on light, six on dark) raise `ValueError`: the reader could not tell them apart.
- **Names:** each sits 4px right of its line's last point, in its line's hue, darkened on light or lightened on dark just enough to read as text (4.5:1, ADR 0005). Names of lines that end close together move apart: vertically only, in the order of their lines, by the least total distance.
- **Fallback:** when the names still cannot be told apart (lines that end almost together), the chart gets a legend in the order the lines end (Huestegge & Philipp, "Effects of spatial compatibility on integration processes in graph comprehension", 2011) and a `FallbackWarning`.
- **Axes:** a category column on x runs in the order the data gives (or a categorical's own order). The y axis spans the data rather than zero, since a line's message is its slope (Few).

## Bullet graphs

A bullet graph shows one measure against a target and a few qualitative ranges, in the space of a single bar (Few, "Bullet Graph Design Specification", 2006):

```python
import pandas as pd
import gestalt

gestalt.use_theme()
scores = pd.DataFrame(
    [
        {"kpi": "Revenue", "actual": 270, "goal": 250, "poor": 150, "fair": 225, "good": 300},
        {"kpi": "Profit", "actual": 22, "goal": 27, "poor": 20, "fair": 25, "good": 30},
    ]
)
gestalt.bullet(scores, label="kpi", value="actual", target="goal", ranges=["poor", "fair", "good"])
```

Each row of the data is one bullet, named at the left and drawn on its own scale. `ranges` names 2 to 5 columns holding the upper bound of each band, from the worst range to the best. The bands are grays from `gestalt.palettes.bands()`: the worst range takes the gray farthest from the background, the others the grays nearest it. The measure is a thin bar and the target a short tick, both in the theme's ink, which stays at least 3:1 against every band. The result is an ordinary Altair facet chart.

## Sparklines

A sparkline is a word-sized line with no axes, gridlines or frame (Tufte, *Beautiful Evidence*, 2006):

```python
gestalt.sparkline(prices, x="day", y="close", marks=("last", "min", "max"), label=True)
gestalt.sparkline(sales, x="month:T", y="revenue", by="region")
```

Each line is 100×20px, 1px wide and in context gray. `marks` dots the last value in the highlight and the lowest and highest in ink; `label=True` writes the last value to the right. With `by`, you get one sparkline per value, named at the left in the order they first appear in the data. The rows share the x scale, and each has its own y scale, since a sparkline shows the shape of its series rather than its size against the others.

## Palettes

Every palette gestalt ships passes `gestalt.check` (ADR 0001):
- **Contrast** (categorical): at least 3:1 against its background.
- **Color-blind separation:** every pair of categorical colors stays apart by CIEDE2000 ΔE ≥ 10 under simulated protanopia, deuteranopia and tritanopia.
- **Lightness order** (ramps): each stop sits farther in lightness from the background than the one before; a diverging ramp does so on both sides of its middle, with arms matched within 5 L\*, and its two ends stay apart under color blindness.

| Palette | Kind | Background | Source | License |
|---|---|---|---|---|
| `palettes.categorical()` | categorical | light | Okabe & Ito (2008): blue, vermillion, green, purple, black | none needed: published color values |
| `palettes.sequential()` | sequential | light | viridis (van der Walt & Smith), yellow → purple, 9 stops | CC0 |
| `palettes.diverging()` | diverging | light | ColorBrewer RdBu (Brewer), 11 stops | Apache-2.0 (see `THIRD_PARTY_NOTICES.md`) |
| `palettes.categorical(dark=True)` | categorical | dark | Okabe & Ito (2008): orange, sky blue, green, yellow, vermillion, blue | none needed: published color values |
| `palettes.sequential(dark=True)` | sequential | dark | viridis (van der Walt & Smith), purple → yellow, 9 stops | CC0 |
| `palettes.diverging(dark=True)` | diverging | dark | derived from ColorBrewer RdBu by `scripts/derive_dark_diverging.py`: gray middle, red and blue arms brightening outward, 11 stops | Apache-2.0 (see `THIRD_PARTY_NOTICES.md`) |
| `palettes.bands()` / `bands(dark=True)` | sequential | light / dark | grays for bullet-graph bands after Few (2006), 5 stops in equal L* steps | none needed: gestalt's own values |

`palettes.CONTEXT_GRAY` (`#8c8c8c`) is for everything not in focus, on either background. `palettes.highlight()` (or `highlight(dark=True)`) is the color for the data in focus. The theme colors ordered categories (`:O`) with evenly spaced samples of the sequential ramp. When a chart has more categories than its palette has colors, Vega starts reusing colors; highlight the series that matters and draw the rest in gray instead.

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

## Layout check

`check()` also takes any Altair chart. It has Vega lay the chart out (through `vl-convert-python`, with no browser), measures where each text label the chart draws lands, and returns the layout rules the chart breaks (ADR 0004):
- **Overlap:** no text label covers another label, or a data mark other than the one it names (Imhof, 1975, via Christensen, Marks & Shieber, 1995).
- **Label proximity:** a label sits at least 1.5 times nearer the mark it names than any other mark, or the reader groups it with the wrong one (Kubovy, Holcombe & Wagemans, 1998, via Wagemans et al., 2012; ADR 0004).
- **Panel alignment:** in a faceted or concatenated chart, panels side by side share their top and bottom edges, and panels one above the other their left and right edges, within 1px, so their axes line up (Wilke, 2019, §21.2; the 1px is gestalt's own choice).
- **Gutter:** the empty band between neighbouring panels, once axis labels and ticks are drawn, is at least 1.5 times the widest spacing inside a panel, between its plot area and its axis labels, so the panels read as separate charts (the same proximity ratio; Bae & Watson, 2014, found alignment alone does not group).
- **Legend order:** a legend that names the chart's lines lists them in the order the lines end, top to bottom (left to right for a horizontal legend), so the eye goes straight from entry to line (Huestegge & Philipp, 2011, measured with eye tracking). Lines ending at the same height may come in either order. `problem.items` is the right order, as the legend's labels: pass it as the color's `sort=` (when the labels are formatted, sort by the values they show); `measured` is how many entries are out of place. A legend counts as naming the lines when each entry is exactly one line, so a legend for groups of lines is not held to it. Line ends don't move with the width, so it is reported once, with `width` `None`.
- **Label contrast:** every text label the chart draws for its data stands at least 4.5:1 against the background, the WCAG minimum for text (ADR 0005).

`check()` pairs each label with the mark it names through the field values Vega-Lite writes into every item's description for screen readers: a label names a line when it carries that line's series (the fields that stay the same along it, such as `region`), and a bar, point or rule when it agrees with it on every field they share. Fields are matched by the titles Vega-Lite gives them, so name the series field the same way in the lines and the labels. This works with `aria=False` too, since `check()` measures a copy of the chart with descriptions on. A label that names no mark, such as a note, is held only to overlap, against every label and mark. Lines, bars, points and rules are measured, and legends for the order of their entries; areas, arcs, axis labels and titles are not.

```python
import altair as alt
import pandas as pd

import gestalt

gestalt.use_theme()
ends = pd.DataFrame({"region": ["East", "North"], "quarter": ["2027-04-01"] * 2, "sales": [55, 57]})
names = alt.Chart(ends).mark_text(align="left").encode(x="quarter:T", y="sales:Q", text="region:N")
chart = names.properties(width="container", height=200)
for problem in gestalt.check(chart, widths=[390, 1280]):
    print(problem.rule, problem.items, problem.measured, problem.width)
# overlap ("label 'East'", "label 'North'") 4.3 390
# overlap ("label 'East'", "label 'North'") 4.3 1280
```

A legend that names the lines gets the order to fix it with:

```python
lines = alt.Chart(df).mark_line().encode(x="month:T", y="sales:Q", color="region:N")
(problem,) = gestalt.check(lines)  # Altair's legend is alphabetical
print(problem.rule, problem.items)
# legend order ('North', 'West', 'East', 'South', 'Central')
lines.encode(color=alt.Color("region:N", sort=list(problem.items)))  # passes
```

A chart whose width is `"container"` is measured at each of `widths` (600px by default), since labels that fit on a desktop can collide on a phone; `problem.width` says which. Any other chart is measured at its own size. For overlap, `measured` is how far the two labels cover each other in px, or how many px of a line run under the label; for label proximity, gutter and label contrast it is a ratio; for panel alignment, the px between edges that should match. Panels are named `panel 1`, `panel 2`… in reading order. Labels are measured with the fonts `vl-convert` renders with, so a browser using other fonts can differ by a pixel or two.

gestalt's own charts pass these rules on light and dark, at 390 and 1280px; a test holds them to it. They are spaced from one scale, `gestalt.theme.SPACING` (4, 8, 16 and 32px): things in one group sit one step apart, such as axis labels 4px from their plot area or a sparkline's value 4px from its line, and separate groups at least the next step up, such as sparkline rows 8px apart, or bullet graphs 16px apart beyond the axis each one draws. A legend sits 16px from the plot, its entries 4px apart. Each step doubles the one before, so a step up always clears the 1.5 times that grouping by proximity needs (ADR 0004).

## Gallery

**[Open the live gallery](https://apmalong.github.io/gestalt/)**: interactive charts on light and dark backgrounds, every palette with its `check()` result, `focus()` (static and on hover), bullet graphs and sparklines. It is rebuilt from `main` on every merge.

The same chart before and after `gestalt.use_theme()`:

| Altair default | gestalt |
|---|---|
| ![A line chart of five regions in Altair's default theme, with a chart frame, gridlines and Vega's default colors](docs/images/before.png) | ![The same chart in gestalt's theme: no frame or gridlines, gray axes, and Okabe–Ito colors](docs/images/after.png) |

What color-blind readers see of each categorical palette. Vega's default colors merge into look-alike olives and grays; gestalt's stay apart:

![Swatches of Altair's default palette and gestalt's palette under normal vision and simulated protanopia, deuteranopia and tritanopia](docs/images/color-blind.png)

Build the gallery locally with `python scripts/build_gallery.py` (writes `build/gallery/index.html`; the charts load Vega from a CDN). Re-render these images with `python scripts/build_gallery.py --images docs/images` after a change to the theme or palettes.

## Development

```sh
uv sync
uv run pytest
uv run ruff check --no-cache . && uv run ruff format --check .
uv run mypy src tests scripts
```
