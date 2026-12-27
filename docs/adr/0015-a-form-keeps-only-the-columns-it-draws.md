# A Form keeps only the columns it draws

A Form's Spec holds the columns its chart draws and no others, besides those gestalt computes from
them, and a Form reads a column of Python `date`s as dates and one of `Decimal`s as numbers (#168).

A Form used to pass its whole table on. A column nobody asked for then travelled in every Spec,
and one of a type JSON has no place for (a `date`, a `Decimal`, a `time`, a `UUID`) stopped the chart
with vl-convert's error, which names no column. Tables from a database often hold such columns. It
also put data in a chart that its reader never sees but anyone who opens the Spec does.

Dates and decimals are what pandas holds as objects although a Form can draw them, so a Form
converts them, rather than refusing a table for how it was loaded. A decimal becomes a float, which
keeps about 15 digits, more than a chart shows. A drawn column holding anything else a Spec cannot
write, such as a `time` or a `UUID`, is refused by name.

A series of dates is written into the Spec as names, since a series is told apart by name (#170):
its day, `2026-01-01`, and its time unless that is midnight. Each date is named by itself, not by
what the rest of the column needs, so it has one name, and one color, in every part of a Dashboard
(ADR 0013).

## Considered options

- Keep every column and convert or drop only those JSON cannot hold: what a Spec holds would then
  depend on the types of columns the chart does not draw.
- Refuse, naming the column: the user would have to drop a column the chart never uses.

## Consequences

- Composing a Form with Altair cannot reach a column the Form does not draw, in a tooltip for
  example. A layer added with `+` brings its own data, so it can draw any column.
- Specs are smaller, which matters most in a Dashboard and in a pipe (ADR 0012).
