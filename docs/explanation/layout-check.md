# Layout check

`gestalt.check(chart, widths=[390, 1280])` has Vega lay a chart out at a phone's and a desktop's width and measures where every mark and label lands. Every Form runs it before it returns. Each pair below shows a chart that fails it on purpose, then the one that passes.

## Labels that collide

Here East and North end three units apart. Written at their line ends by hand, their End labels cover each other, and each sits as near the other line as its own, so a reader can't tell which is which. A label must be at least 1.5 times as far from any other mark as from its own ([ADR 0004](../adr/0004-layout-rules-are-measured-with-a-1-5x-proximity-ratio.md)). `gestalt.lines()` moves the two End labels apart, each the least it can and in the order of their lines, and passes.

<!-- figure: labels -->

## A legend in the order of the lines

Where a chart keeps its legend, readers match entries to lines faster when the legend lists them in the order the lines end, top to bottom (Huestegge & Philipp, 2011). Altair lists them alphabetically; `check()` reports that, with the order to pass as the color's `sort`.

<!-- figure: legend -->

## Panels that run together

Small multiples read as a set of separate charts only when the Gutter between Panels is clearly wider than the gaps inside one: `check()` wants at least 1.5 times the widest gap between a plot area and its axis labels, and Panels that line up within 1px. With `spacing=0` the Panels nearly touch and each line seems to run on into the next; Vega-Lite's default spacing passes.

<!-- figure: panels -->

## Every rule check() measures

`check()` returns each rule a chart breaks as a `Problem` ([ADR 0004](../adr/0004-layout-rules-are-measured-with-a-1-5x-proximity-ratio.md)):

- **Overlap:** no text label covers another label, or a data mark other than the one it names (Imhof, 1975, via Christensen, Marks & Shieber, 1995). `measured` is how far the two cover each other in px, or how many px of a line run under the label.
- **Label proximity:** a label sits at least 1.5 times nearer the mark it names than any other mark, as in [Labels that collide](#labels-that-collide) (Kubovy, Holcombe & Wagemans, 1998, via Wagemans et al., 2012). `measured` is the ratio.
- **Panel alignment:** in a faceted or concatenated chart, Panels side by side share their top edge, where a row is read from, and Panels one above the other their left and right edges, within 1px, so their axes line up (Wilke, 2019, §21.2; the 1px is gestalt's own choice). Panels side by side may differ in height, since each Form sizes its own ([ADR 0004](../adr/0004-layout-rules-are-measured-with-a-1-5x-proximity-ratio.md), as amended). `measured` is the px between edges that should match. Panels are named `panel 1`, `panel 2`… in reading order.
- **Gutter:** the empty band between neighbouring Panels, once axis labels and ticks are drawn, is at least 1.5 times the widest spacing inside a Panel, between its plot area and its axis labels, so the Panels read as separate charts (the same proximity ratio; Bae & Watson, 2014, found alignment alone does not group).
- **Legend order:** a legend that names the chart's lines lists them in the order the lines end, as in [A legend in the order of the lines](#a-legend-in-the-order-of-the-lines): top to bottom, or left to right for a horizontal legend. Lines ending at the same height may come in either order. `items` is the right order, as the legend's labels: pass it as the color's `sort=` (when the labels are formatted, sort by the values they show); `measured` is how many entries are out of place. A legend counts as naming the lines when each entry is exactly one line, so a legend for groups of lines is not held to it. In a concatenation, each legend is held only to the lines of the view it sits beside.
- **Label contrast:** every text label the chart draws for its data stands at least 4.5:1 against the background, the WCAG minimum for text ([ADR 0005](../adr/0005-label-text-takes-its-lines-hue-at-text-contrast.md)).
- **Shared scales:** the Panels of a facet share their x and y scales, so they compare by position: "constancy of design puts the emphasis on changes in data, not changes in data frames" (Tufte, 1990). A facet that resolves a scale as independent fails; `items` names the channel. A concatenation of different charts is not held to it.
- **Panel height:** every Panel's plot is at least 24px tall, the smallest at which readers still estimate a line's values well (Heer, Kong & Agrawala, 2009, measured line charts; holding every Panel to it is gestalt's extrapolation). `measured` is the Panel's height in px.
- **Range frame:** a range frame, an axis line drawn only across the data, runs from its Panel's lowest data value to its highest within 1px at each end, so it shows the data's extent and no other (Tufte, 1983/2001, pp. 130–132; [ADR 0009](../adr/0009-range-frames-are-drawn-as-rules-and-checked.md)). `items` names the frame (`x frame` or `y frame`) and `measured` is the larger miss, in px. A chart that draws no frame is not held to it.
- **One color per value:** a value of a colored field, such as one region, is drawn in one color everywhere in the chart, so a reader who learns its color in one view finds it by that color in every other: constancy of design (Tufte, 1990, p.67). Context gray and the text ink are not counted, so a value drawn gray in one view beside its color in another passes. `items` names the field and the value, and `measured` is how many colors it is drawn in. A `dashboard()` holds to it by giving each value the color the first part to color it gave it.
- **Section gap:** in a concatenation whose views hold views of their own, such as a Dashboard with Sections or with a bullet graph among its parts, the space between two views is at least 1.5 times the widest space between the views inside any one of them, so each reads as one group (the same proximity ratio, applied to views as gestalt's extrapolation). Each view's space is measured from everything it draws: plot areas, axes, labels and titles. `items` names the two views by where they sit, such as `view 2.1` for the first view inside the second (in a Dashboard, its Parts in the order given), and `measured` is the ratio. Views laid out in a grid are not measured. Vega-Lite spaces every concatenation 20px apart by default, so a concatenation of concatenations built by hand with `|` and `&` fails until its outer `spacing` is wider, at least 1.5 times the inner one.
- **Fits its container:** a chart whose width is `"container"` is drawn no wider than the container, axes, legends and titles included, so the reader never scrolls across to see all of it, as WCAG 2.1 asks of text (success criterion 1.4.10, reflow, which exempts charts: holding them to it, and the 1px allowed, are gestalt's own choices). Vega-Lite fits a single view or layer to its container by default, but a stack of views only when its Spec asks for it with `autosize={"type": "fit-x", "contains": "padding"}`; otherwise each part's plot takes the whole width and its axes spill past it. Every Form and every [Dashboard](../reference/dashboard.md) asks for it. `items` is `chart` and `measured` is the width drawn, in px.

A chart whose width is `"container"` is measured at each of `widths`, since labels that fit on a desktop can collide on a phone; `problem.width` says which. Any other chart is measured at its own size. Legend order, shared scales, Panel height and one color per value do not change with the width, so each is reported once, with `width` `None`.

### How labels are matched to marks

`check()` pairs each label with the mark it names through the field values Vega-Lite writes into every item's description for screen readers. A label names a line when it carries that line's series (the fields that stay the same along it, such as `region`), and a bar, point or rule when it agrees with it on every field they share. Fields are matched by the titles Vega-Lite gives them, so name the series field the same way in the lines and the labels. This works with `aria=False` too, since `check()` measures a copy of the chart with descriptions on. A label that names no mark, such as a note, is held only to overlap, against every label and mark. Lines, bars, points and rules are measured, and legends for the order of their entries; areas, arcs, axis labels and titles are not. Labels are measured with the fonts vl-convert renders with, so a browser using other fonts can differ by a pixel or two.

### The spacing scale

gestalt's own charts pass every rule on light and dark, at 390 and 1280px. They are spaced from one scale of 4, 8, 16, 32 and 64px (`gestalt.theme.SPACING`): things in one group sit one step apart, such as axis labels 4px from their plot area, and separate groups at least the next step up, such as small-multiple rows 8px apart, or bullet graphs 16px apart beyond the axis each one draws. A legend sits 16px from the plot, its entries 4px apart. A [Dashboard](../reference/dashboard.md)'s parts sit 32px apart, and its Sections 64px. Each step doubles the one before, so a step up always clears the 1.5 times that grouping by proximity needs.
