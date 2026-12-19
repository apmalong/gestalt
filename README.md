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

Each Form (`lines`, `bars`, `dots`, `scatter`, `slope`, `histogram` and `bullet` so far) takes a pandas DataFrame and the names of its columns. Field types come from the column types, axis titles from the column names, and each row is one point, so aggregate first (except for `histogram`, which counts the rows itself). Before it returns, a Form draws the chart (with `vl-convert-python`) and runs `check()` on it at 390 and 1280px. When the data defeats the Form, it draws a Fallback that passes and warns with a `gestalt.FallbackWarning` saying why; when nothing passes, it raises `ValueError` with the same reason (ADR 0006). The chart carries its theme, so it looks the same in a notebook, a saved file or a web page. Edit the result with Altair as you like, but `check()` it again: gestalt only vouches for what a Form returns.

## Lines

Change over time, each line named where it ends instead of in a legend, so the reader never looks away from the data (Wilke, *Fundamentals of Data Visualization*, 2019, ch. 20):

```python
gestalt.lines(df, x="month", y="sales", series="region", title="Sales by region")
```

- **Colors:** each series takes the next categorical color in the order the lines end, top to bottom (gestalt's own choice, so a fallback legend runs in palette order). The reader could not tell apart more series than the palette has colors (five on light, six on dark), so those are drawn as small multiples instead, with a `FallbackWarning` that ends "pass small_multiples=True to ask for this" (ADR 0007). With `highlight=`, any number of series may be context, but a Focus of more series than colors raises `ValueError`.
- **Names:** each sits 4px right of its line's last point, in its line's hue, darkened on light or lightened on dark just enough to read as text (4.5:1, ADR 0005). Names of lines that end close together move apart: vertically only, in the order of their lines, by the least total distance.
- **Fallback:** when the names still cannot be told apart (lines that end almost together), the chart gets a legend in the order the lines end (Huestegge & Philipp, "Effects of spatial compatibility on integration processes in graph comprehension", 2011) and a `FallbackWarning`.
- **Highlight:** `highlight="East"` (or a list) draws those series in Focus: in color (the highlight first), 2.5px and on top, with every other line 1.5px in context gray underneath (Few, *Now You See It*, 2009; ADR 0003). Only the Focus needs colors, so any number of series can be drawn as context. Every line keeps its name, the context's in a readable gray; a fallback legend names the Focus only, since gray lines cannot be told apart by a legend.
- **Axes:** a category column on x runs in the order the data gives (or a categorical's own order). The y axis spans the data rather than zero, since a line's message is its slope (Few).

## Bars

Magnitudes as bars, each starting at zero (Cleveland & McGill, 1984: a bar's message is its length):

```python
gestalt.bars(sales, x="revenue", y="region")  # names on y: horizontal bars
gestalt.bars(monthly, x="month", y="revenue")  # dates on x: vertical bars
gestalt.bars(sales, x="revenue", y="region", highlight="East")
gestalt.bars(sales, x="revenue", y="region", series="year", small_multiples=True)
```

`x` and `y` are the axes drawn, and the column types decide which way round is allowed (ADR 0008): names run down y, so each reads level at any length, and dates or an ordered categorical run along x, so time reads left to right. The other way round raises `ValueError` with "swap x and y". Names sort by value, largest first (Few, *Show Me the Numbers*); dates and ordered categories keep their own order. Negative values grow from a zero rule in ink, and the value axis carries light gridlines rather than a number on each bar. Horizontal bars are 16px thick with 8px between them, so the chart grows with the bars; vertical bars share 300px of height.

Every bar takes one color, the highlight; `highlight=` keeps it for the bars named and turns the rest context gray. A `series` is drawn only as small multiples, in the pattern of the sparklines (ADR 0007): stacked on shared scales, each series named at its left, in context gray unless `highlight=` names it, the axis along x under the last only. Bars over time become one 24px row per series, Tufte's sparkbars, their numbers at the right of the first row and, at that size, no gridlines. Horizontal bars keep a panel per series, named beside its first bar, with the names in one order by their median across the series (Cleveland, *Visualizing Data*, 1993). Panels sit one above another rather than side by side because Vega-Lite gives each panel in a row the container's whole width.

## Dots

Cleveland's dot plot: one dot per name on one common scale, position being the most accurate judgement a reader makes (Cleveland & McGill, 1984):

```python
gestalt.dots(ratings, x="rating", y="city")
gestalt.dots(ratings, x="rating", y="city", series="year")  # one dot per year on each row
gestalt.dots(ratings, x="rating", y="city", series="year", highlight="2027")
```

Names run down y, each with a light dotted guide line to its dots, and the x axis spans the data rather than zero, since a dot's message is its position, not a length. Dates raise `ValueError` pointing to `lines()`, and names on x "swap x and y" (ADR 0008). Rows sort by value, largest first, or with a `series` by their median across it (Cleveland, *Visualizing Data*, 1993); an ordered categorical keeps its own order.

With a `series`, each series takes the next categorical color and a legend above the plot lists them in the order their dots sit on the first row, left to right. More series than the palette has colors are drawn as small multiples instead, with a `FallbackWarning` ending "pass small_multiples=True to ask for this"; `small_multiples=True` asks for them, stacked as for bars. `highlight=` names series when there is a series, otherwise names; a Focus of more series than colors raises `ValueError`.

## Scatter plots

Points placed by two quantities, one on each axis:

```python
gestalt.scatter(cars, x="Weight (t)", y="mpg")
gestalt.scatter(cars, x="Weight (t)", y="mpg", series="maker")
gestalt.scatter(cars, x="Weight (t)", y="mpg", series="maker", highlight="Corvo")
```

Points are open circles, so points that overlap stay visible through each other (Cleveland, *The Elements of Graphing Data*, 1985). Each axis is a range frame: its line runs only from the data's lowest value to its highest, so the frame itself shows the data's extent, and the scale spans the data rather than zero, its ticks inside the data's range (Tufte, *The Visual Display of Quantitative Information*, pp. 130–132; ADR 0009). Dates raise `ValueError` pointing to `lines()`.

With a `series`, each series takes the next categorical color, and a legend above the plot names them in the order of the data; points carry no labels (Wilke labels a scatter plot's groups, not its points). More series than the palette has colors are drawn as small multiples instead, with a `FallbackWarning`; `small_multiples=True` asks for them, one titled panel per series, stacked, each framed to its own points. `highlight=` names the series in Focus and needs a `series`; a Focus of more series than colors raises `ValueError`.

## Slopegraphs

Each series compared between two points, one line apiece (Tufte, *Beautiful Evidence*, 2006):

```python
gestalt.slope(years, x="year", y="Sales index", series="region")
gestalt.slope(years, x="year", y="Sales index", series="region", highlight="West")
```

Each line is named with its value at both ends, "East 112" at the left and "131 East" at the right, so names, numbers and slopes read at once with no value axis, gridline or legend; the two points head their columns above the plot. Numbers take thousands separators and only the decimals the data uses. End labels that would collide move apart, as they do in `lines`, and a thin leader ties each name at that end to its point, so no name is read as its neighbour's. Lines and names are in ink, so any number of series can be compared; `highlight=` puts series in Focus, in the categorical colors over the rest in Context gray. `x` must hold exactly two points, otherwise `ValueError` points to `lines()`, and each series needs a value at both.

## Histograms

How the values of one quantity spread:

```python
gestalt.histogram(trips, x="Trip (min)")
gestalt.histogram(trips, x="Trip (min)", series="line", small_multiples=True, highlight="Blue")
```

Each row is one value, so a histogram takes the data unaggregated. Bars over touching bins count the rows in each, from zero (Cleveland & McGill, "Graphical perception", 1984). The bin width follows the Freedman–Diaconis rule (1981), twice the interquartile range over the cube root of the number of values, rounded to the nearest 1, 2 or 5 times a power of ten, so the edges fall on round numbers; there is no parameter for it. Whole numbers take bins at least 1 wide, and a far outlier widens the bins rather than drawing more than 64. When the middle half of the values is one value, Sturges' rule ("The choice of a class interval", 1926) is used instead. The x axis is a range frame from the first bin's start to the last bin's end (ADR 0009), and it lies along zero, so it is also the bars' baseline. Missing values are left out; a column of one value, or an infinity, raises `ValueError`.

A `series` is drawn only as small multiples, since histograms laid over each other hide each other: `small_multiples=True` stacks one titled panel per series on shared bins and scales, in Context gray, with `highlight=` putting series in Focus. A `series` without `small_multiples=True`, or `highlight=` without a `series`, raises `ValueError`.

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
gestalt.bullet(scores, x="actual", y="kpi", target="goal", ranges=["poor", "fair", "good"])
```

Each row of the data is one bullet: `x` is the measure and `y` its name, at the left. Each bullet is drawn on its own scale. `ranges` names 2 to 5 columns holding the upper bound of each band, from the worst range to the best. The bands are grays from `gestalt.palettes.bands()`: the worst range takes the gray farthest from the background, the others the grays nearest it. The measure is a thin bar and the target a short tick, both in the theme's ink, which stays at least 3:1 against every band. Like every Form it carries its theme and is checked before it is returned; with no Fallback, one that fails is refused.

## Small multiples

The same line chart drawn once per series, in compact rows on shared scales, so the rows compare by position (Tufte, *Envisioning Information*, 1990):

```python
gestalt.lines(sales, x="month", y="revenue", series="region", small_multiples=True)
gestalt.lines(prices, x="day", y="close", small_multiples=True)  # a single row
```

Each row is 24px tall (Heer, Kong & Agrawala, 2009) and fills the container's width. Its name sits at the left, its line is 1px in context gray (or a highlight color for a series in `highlight=`), and its last value is dotted in the highlight, its lowest and highest in ink, as on Tufte's sparklines. The rows run in the order the lines end. They share both scales: one y axis shows on the first row and one x axis under the last. Series of very different sizes flatten against each other, a sign they belong on separate charts (ADR 0007).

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
- **Shared scales:** the panels of a facet share their x and y scales, so they compare by position: "constancy of design puts the emphasis on changes in data, not changes in data frames" (Tufte, 1990). A facet that resolves a scale as independent fails; `problem.items` names the channel. It is read from the spec, so it is reported once, with `width` `None`. A concatenation of different charts is not held to it.
- **Panel height:** every panel's plot is at least 24px tall, the smallest at which readers still estimate a line's values well (Heer, Kong & Agrawala, 2009, measured line charts; holding every panel to it is gestalt's extrapolation). `measured` is the panel's height in px. Heights don't change with the width, so it is reported once, with `width` `None`.
- **Range frame:** a range frame, an axis line drawn only across the data, runs from its panel's lowest data value to its highest within 1px at each end, so it shows the data's extent and no other (Tufte, 1983/2001, pp. 130–132; ADR 0009). `problem.items` names the frame (`x frame` or `y frame`) and `measured` is the larger miss, in px. gestalt draws its frames as rules named `gestalt_range_frame_x` or `_y`; a chart that draws none is not held to it.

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

gestalt's own charts pass these rules on light and dark, at 390 and 1280px; a test holds them to it. They are spaced from one scale, `gestalt.theme.SPACING` (4, 8, 16 and 32px): things in one group sit one step apart, such as axis labels 4px from their plot area and separate groups at least the next step up, such as small-multiple rows 8px apart, or bullet graphs 16px apart beyond the axis each one draws. A legend sits 16px from the plot, its entries 4px apart. Each step doubles the one before, so a step up always clears the 1.5 times that grouping by proximity needs (ADR 0004).

## Gallery

**[Open the docs site](https://apmalong.github.io/gestalt/)**: each Form's reference page with its chart live on the background the site's light/dark toggle picks, and its `check()` result. The single-page gallery, with the palettes side by side on light and dark, is at [gallery/](https://apmalong.github.io/gestalt/gallery/). Both are rebuilt from `main` on every merge.

The same chart before and after `gestalt.use_theme()`:

| Altair default | gestalt |
|---|---|
| ![A line chart of five regions in Altair's default theme, with a chart frame, gridlines and Vega's default colors](docs/images/before.png) | ![The same chart in gestalt's theme: no frame or gridlines, gray axes, and Okabe–Ito colors](docs/images/after.png) |

What color-blind readers see of each categorical palette. Vega's default colors merge into look-alike olives and grays; gestalt's stay apart:

![Swatches of Altair's default palette and gestalt's palette under normal vision and simulated protanopia, deuteranopia and tritanopia](docs/images/color-blind.png)

Build the site locally with `uv run mkdocs build --strict` (writes `site/`, the gallery included; the charts load Vega from a CDN), or serve it with `uv run mkdocs serve`. Re-render these images with `python scripts/build_gallery.py --images docs/images` after a change to the theme or palettes.

## Development

```sh
uv sync
uv run pytest
uv run ruff check --no-cache . && uv run ruff format --check .
uv run mypy src tests scripts
uv run mkdocs build --strict
```
