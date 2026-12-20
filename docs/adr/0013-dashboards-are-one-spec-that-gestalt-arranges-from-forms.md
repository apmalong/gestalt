# Dashboards are one Spec that gestalt arranges from Forms

gestalt combines charts by juxtaposing them (Munzner's juxtapose; separate charts beat one shared
space when the eye travels far, Javed, McDonnel & Elmqvist 2010, measured). `dashboard(*parts,
title=None)` takes Forms, most important first, and returns one Spec. gestalt stacks, spaces,
lines up and checks the parts in that order, so the user decides only what matters most and it is
read first, after Few's "most important at the top left, in viewing order" (Few 2006, pitfall 9). A
Dashboard nested as a part is a Section, its title the section's heading. The `gestalt dashboard`
Command does the same with Specs given as files or one per line on stdin (#104, ADR 0012).

**One Spec, checked where Forms are.** A Dashboard is a single Vega-Lite Spec. `check()` measures
it whole, `gestalt render` draws it, and it pipes like any other Spec. One Spec cannot reflow
between a phone and a desktop, so a Dashboard is checked at the Forms' own widths, 390 and 1280px.
Few's single-screen rule therefore often gives way on a desktop: every part takes a row of its
own.

**gestalt arranges; the user only orders.** Each part takes a row of its own, in the order
given, and so does each Section.

*Amended in milestone 11 (#136).* This ADR first had gestalt try neighbouring compact Forms
(bullet, bars with names down y, dots) as pairs side by side, at most two across, keeping a pair
only if it passed `check()` at both widths. Measured in Chrome and with vl-convert, a Vega-Lite
Spec that asks to fit its container and holds views side by side anywhere is drawn 0px wide, and
without that fit its full-width rows run past the container. A Spec cannot give a view half its
container's width either. So one Spec can fill its container or hold a pair, not both, and pairs
were dropped. Panels side by side still share their top edge (ADR 0004, as amended), for charts
built by hand with Altair's `|`.

**Whitespace and titles enclose a Section.** A shared background (common region) groups most
strongly (Palmer 1992; Bae & Watson 2014, both measured), but a Vega-Lite Spec can give a section
of a concatenation only a title and spacing, not a fill. Tinting each Panel instead would group
each Panel on its own, and drawing regions after the fact would make the Spec draw differently in
other renderers. So a Section is set apart by space, one step up the Spacing scale: 32px between
parts, 64px between Sections, which `check()` holds to the 1.5x Proximity ratio. Sections nest one
level deep: each level doubles the space around it, and a second would need a 128px step the
Spacing scale does not have. Titles differ by size along a cited
typographic scale, all in the theme's normal weight: the Dashboard's largest, then a Section's,
and a part keeps the text and size of the title its Form gives it. Every title starts on the
Dashboard's left edge, the furthest left anything in it is drawn, so the headings read down one
line whatever the labels beside each chart (#147; Wilke 2019, section 21.2).

*Amended in milestone 11 (#137).* This ADR first spaced parts 16px apart and Sections 32px. A
stacked Form, such as a bullet graph or small multiples of bars, already puts its own rows 16px
apart, and measured in a Dashboard its rows sat as far apart as the parts (15.5px both), so a
reader could not tell where it ended. Parts went one step up to 32px and Sections to 64px, a new
step of the Spacing scale, and the section gap rule holds every concatenation of concatenations to
the ratio, stacked Forms included.

**What the parts share.** A value keeps one color across the Dashboard: the first part to color it
fixes its color, later parts follow, and Context gray stays gray (Tufte's constancy of design,
Envisioning Information p.67). Parts of the same Form plotting the same fields share their axis
ranges, the reasoning of the shared-scales rule for facets, since that is where juxtaposition is
comparison; different Forms keep their own. The background comes from the parts.

**Refusals.** `dashboard()` refuses: a part that is not a Form or a Dashboard of Forms; parts drawn
for different backgrounds; a Section inside a Section; no parts; more colored values of one field
than the palette holds; values one part draws in one color, a Highlight's, that a later part tells
apart; and a whole that fails `check()`, with what `check()` found.

## Considered options

- Altair's own `|` and `&`, with Forms dropping their config: no new names, but the Spec would no
  longer carry its look (ADR 0012), and nothing would place, line up or check the parts.
- Two functions, `side_by_side` and `stacked`, or a grid of rows: predictable, but the user designs
  the layout. Since #136 a Dashboard does stack its parts, but from one call with nothing to choose
  but the order; `side_by_side` would meet the same 0px drawing as pairs did.
- Operators on a Form subclass doing gestalt's work: Altair's own methods return plain charts, so
  the behaviour would vanish after `.properties()`.
- Checking Dashboards at desktop widths only, a fixed size, or one Spec per screen: each gives real
  grids, but they leave phones unchecked, break the container-width rule, or break one Spec.
- Superimposing two Forms, and nesting charts in a table: out of scope. A comparison on one scale
  becomes a Form of its own, as the bullet graph did.

## Consequences

- Every Form's Spec carries a mark naming its Form, so a part is recognised the same way from
  Python and from the command line.
- `check()` gains four rules that hold for any chart, hand-built ones included: a chart fits the
  container it is measured at; Section gaps clear the gaps inside them by 1.5x; parts of the same
  Form on the same fields share their ranges; and a value is drawn in one color throughout. Panel
  alignment asks Panels side by side to share only their top edge.
- Vega-Lite fits a single view to its container by default, but a stack of views only when its
  Spec asks, with `autosize: {"type": "fit-x", "contains": "padding"}`; without it each part's plot
  takes the container's whole width and its axes spill past the edge. So every Form's Spec and
  every Dashboard asks for it, and `check()` and `gestalt render` draw a Spec in a container as a
  page does. Views side by side each take their own width, and asking them to fit draws nothing,
  so a Dashboard puts every part on a row of its own.
- A Dashboard is static: it adds no tooltips, selections or filters. Tooltips on Forms, page layout
  around Specs and key-figure tiles are out of scope.
- Desktop Dashboards are tall, by the choice of one Spec checked at a phone's width too.
- A part's colors and ranges can differ from the same Form drawn alone; its labels and legend stay
  true to what it draws.
