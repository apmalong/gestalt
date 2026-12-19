# Range frames are drawn as rules and checked against the data

`scatter` frames both axes and `histogram` its x axis with Tufte's range frame: each axis line
runs only from the data's lowest value to its highest, so the frame shows the data's extent
("The frame lines should extend only to the measured limits of the data", *The Visual Display
of Quantitative Information*, 2nd ed., 2001, pp. 130–132). Vega-Lite's axis line always spans
the whole scale, so gestalt turns it off and draws each frame as a rule mark from the minimum
to the maximum, named so `check()` can find it. The scale spans the data, not zero or a rounded
end, with a few pixels of padding so the end points clear the frame, and the axis keeps only
the nice ticks inside the data's range; the minimum and maximum get no labels of their own.

`check()` gains a "range frame" rule: where a chart draws a frame, it must run from the data's
minimum to its maximum within 1px, measured on the rendered chart like the other layout rules.
A plain Altair chart with an ordinary axis is not failed for lacking one.

The alternatives were Vega-Lite's own axis line, which cannot stop short of the scale's ends,
and a scale cut to the data with no padding, which puts the end points on the frame and the
axis labels. Drawing the frame as rules costs a layer per axis and a rule `check()` has to
measure, but it is the only way to draw what Tufte describes, and checking it keeps a frame
from claiming an extent the data does not have.

## Consequences

- `slope` has no axes and so no frame. `lines` and `dots` keep their axes for now; a later
  ticket may frame them.
- A frame is drawn only where the data's extent is the message: the y axis of a histogram
  counts from zero.
- A histogram's bars reach the edges of their bins, not the data's minimum and maximum, so its
  frame runs from the first bin's start to the last bin's end: the extent the marks draw, which
  is what `check()` measures. Its count axis starts at zero at the plot's bottom edge, so the
  frame lies along zero and is the bars' zero rule too; a second, full-width rule would hide it.
- Labels at the minimum and maximum, which Tufte also uses, would crowd the nice ticks on a
  phone and are left out.
