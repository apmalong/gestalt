# Forms verify what they build and fall back with a warning

Every Form draws the chart it built through Vega (vl-convert) and runs `check()` on it at 390 and
1280px before returning it. When the data defeats the Form asked for (fifteen series for `lines`,
say), the Form draws a Fallback instead: another Form, such as small multiples, that passes
`check()`. It raises a `gestalt.FallbackWarning` whose message is the refusal the developer would
otherwise have seen, plus what was drawn instead and, where an option draws it directly, how to
ask for it (a Form gains no option just to name its Fallback). Only when no Fallback passes does
the Form refuse, with that same message.

The goal is that a developer cannot get a chart that breaks the principles out of a Form. Rules
that can be predicted from the data (the number of series, the length of the labels) could be
decided without drawing, but text widths, line ends and name collisions are only known once Vega
has drawn the chart, so the guarantee needs the drawing. It costs a quarter to half a second per
chart. Refusing outright was the simpler alternative; the owner chose a Fallback so the developer
always gets a readable chart, with the warning keeping the substitution visible.

## Consequences

- A Form's output may be a different chart from the one asked for; the warning says so every time.
- Each Form's ticket names its Fallbacks; a Form with none refuses.
- `check()` stays public, for charts a developer edits in raw Altair after a Form returns them.
  Edits void the guarantee; nothing checks charts automatically at display or save.
- Building a chart needs vl-convert at run time, not only in tests.
