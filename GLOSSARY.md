# gestalt

gestalt makes charts whose defaults follow the research on how people read graphics. This glossary
names the concepts those defaults are built from.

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
The one color reserved for the data in focus when the rest is drawn in context gray.
_Avoid_: Accent, emphasis color

## Checks

**Check**:
A test of a palette against the color rules: contrast, color-blind separation, lightness order and
arm balance.

**Lightness order**:
The rule that a ramp's stops move steadily away from the background in lightness, outward from its
low end (sequential) or its middle (diverging).

**Arm balance**:
The rule that the two arms of a diverging ramp match in lightness at mirrored stops.

**Problem**:
One rule a palette breaks, with the colors involved, the measured value and the threshold.
_Avoid_: Error, violation, warning
