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
- Small multiples of horizontal bars and of dots sit side by side, sharing the names at the
  left; small multiples of vertical bars stack in rows, sharing the time axis, as `lines` does.
