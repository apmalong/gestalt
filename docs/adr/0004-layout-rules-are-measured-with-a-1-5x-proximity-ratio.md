# Layout rules are measured, with a 1.5x proximity ratio

`check()` measures a chart's layout the way it measures a palette's colors, so "cohesive" is a
number and not a matter of taste. It reads positions from the Vega scenegraph (vl-convert), at one
or more widths, and finds Groups from the chart's own structure rather than asking the user.

Every Proximity rule uses one threshold: the space inside a Group must be at least 1.5 times
smaller than the space to anything outside it. Kubovy, Holcombe & Wagemans (1998) measured that
grouping depends on the ratio of competing distances, and that past about 1.5 people almost never
group along the longer one (via Wagemans et al. 2012, section 3.3.3). Those experiments used dot
lattices; applying the ratio to labels, titles and Panels is gestalt's extrapolation. No source we
found gives a measured distance from a label to its line or a measured Gutter width
(`docs/research/layout.md`).

The 1px tolerance for aligned Panel edges is gestalt's own choice, with no source behind it.

Panels side by side share their top edge, and their bottom edge too when their heights match;
Panels stacked share their left and right edges. Their axes then line up, so the reader can compare
across them (Wilke, 2019, section 21.2).

*Amended in milestone 11 (ADR 0013, itself amended in #136).* This ADR first required Panels side by side to share both
edges even when one was meant to be taller. Two Forms side by side size their height from their
own data (a bar per name, a row per measure), so they rarely match; stretching one to the other's
height would override the Form's own sizing. Side by side, the top edge is where a row is read
from and where the titles start, so that edge stays shared.

## Consequences

- The Spacing scale doubles at each step (4, 8, 16, 32, 64px), so a gap one step up always clears
  1.5x: charts built from it pass Proximity by construction.
- Each rule arrives with the milestone that first needs it (`docs/plan.md`); a later finding with
  a measured number replaces gestalt's own value, recorded by amending this ADR.
- Banking to 45 degrees is not a rule: Talbot, Gerth & Hanrahan (2012) measured that it is
  generally not optimal. Aspect ratio is compared with arc-length banking (Talbot et al. 2011) and
  only ever reported as a warning. *Amended in milestone 12 (#157):* `lines()` raises a
  `BankingWarning` when its plot, drawn 390px wide, is under half its banked ratio, a margin that
  is gestalt's own, and the warning gives the height that banks it. A chart wider than banked
  never warns, since Talbot et al. (2012) found ratios near or wider than banking read best.
  `check()` has no banking rule; small multiples and the other Forms are not banked.
- A source reached only through a review or abstract is cited that way ("via ...") in code and
  docs.
