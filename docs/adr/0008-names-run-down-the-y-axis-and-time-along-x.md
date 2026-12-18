# Names run down the y axis and time along x

`bars` and `dots` take `x` and `y` as the axes they draw, as `lines` and `bullet` do, and the
field types decide which way round is allowed. Nominal names go on y, so bars run horizontally
and every name reads level, left-aligned, at any length (Few, *Show Me the Numbers*, 2nd ed.,
2012). Dates and ordered categories go on x, so time runs left to right as readers expect, and
bars over time stand vertically. Data the other way round is refused with "swap x and y";
`dots` refuses dates outright, since a dot plot over time is a line chart without its line, and
points to `lines()`.

Two alternatives were weighed. Role names (`bars(data, category, value)`) would let gestalt
choose the orientation freely, but give bars a call shape unlike every other Form. Literal axes
with no rule would let a developer put long names on x, where they collide or rotate. The owner
chose one call shape and one rule, so a developer never has to think about orientation and
cannot pick the wrong one.

## Consequences

- There is no `horizontal=` or `orient=` option.
- Nominal bars and dot rows sort by value, largest first (Few); dates and ordered categories
  keep their own order. There is no `sort=` option.
- `dots` draws no time, so it has nothing to put along x but its values: an ordered category,
  such as survey answers, may run down its y axis, in its own order.
- Small multiples of bars and of dots stack their panels one above another, each filling the
  container's width, as `lines` stacks its rows; the axis along x is labelled under the last
  panel only. Panels side by side, sharing one set of names, were the first choice, but
  Vega-Lite gives each panel of a row the container's whole width, so a row of panels
  overflows any screen; the owner chose stacking over a fixed width that would run off a
  phone.
- Bar small multiples follow the sparklines' pattern (ADR 0007): each series named at its
  left, in Context gray unless in Focus, and bars over time drawn as 24px rows, Tufte's
  sparkbars. Dot small multiples title each panel above it.
