# gestalt

gestalt makes charts whose defaults follow the research on how people read graphics. This glossary
names the concepts those defaults are built from.

## Forms

**Form**:
A kind of chart gestalt builds whole from data and the names of its fields, such as lines, bars
or a slopegraph, with every design default already applied.
_Avoid_: Chart type, builder, template

**Fallback**:
The Form gestalt draws instead when the data defeats the one asked for, such as small multiples
in place of too many lines; it always comes with a warning saying why, and how to ask for it
where an option draws it.
_Avoid_: Downgrade, substitution

## Color

**Palette**:
An ordered set of colors for one kind of encoding on one background, with the published source it
comes from.
_Avoid_: Color scheme, color map

**Categorical palette**:
A palette for unordered categories, where every color must stay distinct from every other.
_Avoid_: Qualitative palette, nominal palette

**Ramp**:
A sequential or diverging palette: colors whose lightness carries an order.
_Avoid_: Gradient, color scale

**Sequential ramp**:
A ramp for ordered values, running from near the background (little) to far from it (much).

**Diverging ramp**:
A ramp for values on either side of a meaningful midpoint; the midpoint sits nearest the
background and its two arms move away from it in matched steps.

**Background**:
The surface a chart is drawn on, light or dark. Every palette belongs to one background, because
contrast and lightness order are measured against it.

**Context gray**:
The single gray used for everything that is not the data in focus: axes, labels and de-emphasized
data.
_Avoid_: Muted color, background color

**Highlight**:
The one color reserved for the data in focus when the rest is drawn in context gray. In a
Dashboard, a value an earlier part colored keeps that color in its Highlight.
_Avoid_: Accent, emphasis color

## Emphasis

**Focus**:
The data a chart is about, drawn in the Highlight (or the first categorical colors, for several
series) while the rest of the data stays in Context gray. It is named among what color tells
apart: the series when there is one, otherwise the bars or rows.
_Avoid_: Selection, emphasis (to highlight a series is to put it in Focus; the Highlight is the color)

**Bullet graph**:
A bar showing one measure against a target and a few qualitative Bands, after Few; a compact
replacement for a gauge.
_Avoid_: Gauge, meter, progress bar

**Band**:
One qualitative range behind a Bullet graph's measure, such as poor, satisfactory or good, drawn in
a shade of gray.
_Avoid_: Zone, threshold

**Dot plot**:
Names down the side, each with a dot at its value on one common scale, after Cleveland; with
several series, one dot per series on each name's row.
_Avoid_: Lollipop chart, strip plot

**Slopegraph**:
Series compared between exactly two points, such as two years: one line each, named with its
value at both ends, the two points heading their columns, with no value axis, after Tufte.
_Avoid_: Slope chart, bump chart (a bump chart ranks over many points)

**Scatter plot**:
Points placed by two quantities, one on each axis, to show how they vary together.
_Avoid_: Scatter chart, bubble chart (a bubble chart sizes its points by a third quantity)

**Histogram**:
How the values of one quantity are distributed: bars over touching ranges of equal width, each
as tall as the number of values in its range.
_Avoid_: Bar chart (a bar chart's bars stand for named things, apart)

**Small multiples**:
The same chart drawn once per series, in compact Panels on shared scales, so the series compare
by position; lines drawn small this way are what Tufte calls sparklines, and bars over time
sparkbars.
_Avoid_: Sparkline, facets, trellis, mini charts

## Checks

**Check**:
A test of a palette against the color rules (contrast, color-blind separation, lightness order and
arm balance), or of a chart against the layout rules (overlap, proximity, alignment, gutter, label
contrast, legend order, shared scales, shared ranges, panel height, range frame, fits its
container, section gap and one color per value). Every Form checks the chart it builds.

**Lightness order**:
The rule that a ramp's stops move steadily away from the background in lightness, outward from its
low end (sequential) or its middle (diverging).

**Arm balance**:
The rule that the two arms of a diverging ramp match in lightness at mirrored stops.

**Problem**:
One rule a palette or chart breaks, with the colors or items involved (or, for an order, the order
they should come in), the measured value and the threshold.
_Avoid_: Error, violation, warning

## Layout

**Group**:
Things a reader should see as belonging together, such as a label and the mark it names, a title
and its subtitle, or one facet Panel. A chart's groups come from its own structure.
_Avoid_: Cluster, block

**Proximity**:
The rule that the space inside a Group is clearly smaller than the space to anything outside it:
at least 1.5 times smaller, after the Gestalt law of proximity.
_Avoid_: Closeness, nearness

**Panel**:
One plot area of a chart drawn in several: a cell of a faceted chart (the same chart for one
value of a field), or one view of a concatenated chart.
_Avoid_: Subplot, tile

**Gutter**:
The empty space between two Panels.
_Avoid_: Margin, padding, gap

**Furniture**:
What a chart draws that is not data but takes up room around it: axis labels, ticks, axis lines,
titles and headers.
_Avoid_: Chrome, decoration

**Range frame**:
An axis line drawn only from the data's lowest value to its highest, so the frame itself shows
the data's extent, after Tufte.
_Avoid_: Axis domain, trimmed axis

**End label**:
The name of a series written just past the last point of its line, in place of a legend entry.
_Avoid_: Line label, annotation

**Spacing scale**:
The fixed set of distances gestalt spaces things by. Inside a Group takes one step; between Groups
at least the next step up.
_Avoid_: Spacing tokens, grid

**Banking**:
Choosing a line chart's width-to-height ratio from its data, so its slopes read well; gestalt
computes it by arc length and only warns.
_Avoid_: Aspect-ratio correction, auto-sizing

## Composition

**Dashboard**:
Several Forms shown together as one chart under a title, placed by gestalt in the order of
importance their maker gives them.
_Avoid_: Composition, layout, report, page

**Part**:
One of the charts a Dashboard is made of: a Form, or a Section.
_Avoid_: View, tile, widget, component, panel (a Part may hold several Panels)

**Section**:
A Dashboard inside another, holding Parts that belong together; its title is the Section's
heading.
_Avoid_: Group (a Group is any set a reader should see as one), sub-dashboard

## Command line

**Spec**:
A whole chart written down, its data and its look included, in a form any charting tool can draw
the same way; what one step of the command line hands to the next.
_Avoid_: JSON, chart file; a spec issue, which plans a milestone, is a different thing

**Command**:
One step of gestalt's command line, doing one job. A Form Command makes a Spec from a table; the
others check a Spec, arrange Specs into a Dashboard, or turn a Spec into an image or a page.
_Avoid_: Subcommand, tool, script
