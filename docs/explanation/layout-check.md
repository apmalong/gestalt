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
