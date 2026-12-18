# Sparklines are small multiples of lines, on a shared scale

There is no sparkline Form. `lines(..., small_multiples=True)` draws one compact row per series:
the series' name at the left, its line in Context gray (or the Highlight for a series in Focus),
dots on its last value in the Highlight and its lowest and highest in ink, about 24px tall, the
width filling the container. Every row shares the x scale and the y scale; one y axis shows on
the first row and one x axis under the last. Without a series it draws a single row. The same
option goes on each later Form (bars, dots, slopegraphs) as it arrives.

A separate sparkline Form was the alternative. It would keep Tufte's word-sized line exactly:
100 by 20px, no axes, each row on its own y scale so that series of 1, 100 and 10,000 all show
their shape. The owner chose one Form for lines, because a sparkline is lines drawn small, and
one option for small multiples on every Form. Small multiples exist to be compared, so they share
their scales (Tufte, *Envisioning Information*, 1990); series of very different size flatten
against each other, a sign they belong on separate charts.

## Consequences

- `sparkline()` is removed. A sparkline's own y scale, its fixed 100px width and an axis-free
  row are out of scope.
- `small_multiples=True` splits by `series`. Splitting by a second field (several lines per
  panel) is out of scope.
- `check()` holds every faceted chart to shared x and y scales, and every Panel, a facet's or a
  concatenation's, to a 24px minimum height, with no exception for sparklines. A concatenation
  is not held to shared scales, since its views may be different charts (a bullet graph's rows
  each keep their own scale); `lines()` shares its rows' scales itself.
- `lines()` with more series than the palette has colors falls back to small multiples, with a
  `FallbackWarning` that says "pass small_multiples=True to ask for this" (ADR 0006).
