# The CLI pipes Vega-Lite JSON between single-purpose commands

gestalt's command line composes the Unix way, so that a shell pipeline or a service can build a
chart one step at a time, and so that the dashboards of the Composition and dashboards milestone
can be built from the same parts. Three choices make that work (#108).

**A Spec is the unit.** What flows between Commands is the chart's Vega-Lite JSON: one line of
compact JSON with its data inline, written to stdout and read from stdin. Vega-Lite is an open
format, so a Spec from gestalt goes on to any tool that reads it, such as vl-convert or Vega-Lite's
own `vl2svg`, and a Spec from another tool can come in to be checked.

**Each Command does one job.** A Form Command (`gestalt lines`, `gestalt bars`…) turns a table
into a Spec; `gestalt check` passes a Spec through when it passes `check()` and stops the pipe when
it does not; `gestalt render` turns a Spec into SVG, PNG, PDF or HTML:

```sh
gestalt lines --x month --y sales --series region < sales.csv | gestalt check | gestalt render svg > chart.svg
```

A Form Command's flags are generated from its Form's signature, so the Command line and the
Python API cannot drift apart.

**The theme travels inside the Spec.** A Form's chart carries the config of the theme it was made
under (`form.finished`), so its Spec draws the same in any renderer, in any process, with no
theme turned on there. `render` therefore takes no theme flag; a Form Command takes `--dark`.

The alternatives were one Command that does everything, `gestalt lines data.csv -o chart.svg`,
which cannot hand a chart to another tool or take one from it; and Specs without their theme,
which would draw differently wherever no gestalt theme is on. The cost of the choices made: a
large table makes a large Spec, since its data is inline, and combining Specs needs gestalt's own
function to lift each part's theme to the top, since Vega-Lite allows config only at a Spec's top
level and Altair refuses it inside a concatenation (#104, the Composition and dashboards
milestone).

## Consequences

- Exit codes are shared: 0 when a chart was drawn (a `FallbackWarning`, or since milestone 12 a
  `BankingWarning`, goes to stderr), 1 when
  gestalt refused the data or `check` found problems, 2 when a Command was misused. stderr carries
  the same messages as the Python API.
- A service can call any stage, and need not render through gestalt.
- Commands are non-interactive and deterministic, and make no network calls, so a service can run
  them as they are. One exception: `gestalt render pdf` draws the same each time, but its bytes
  differ between runs, since vl-convert's PDF writer orders its resources differently in each
  process. Text is drawn in the machine's own fonts, so an image's bytes can differ between
  machines.
