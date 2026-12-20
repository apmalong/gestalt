"""Dashboards: Forms that gestalt arranges into one Spec, in the order of importance their maker
gives (ADR 0013)."""

from typing import cast

import altair as alt

from gestalt import layout
from gestalt.form import FORM_TAG, form_of, verified
from gestalt.palettes import BACKGROUND_COLORS
from gestalt.theme import SPACING, TopLevel

TITLE_SIZE = 21
"""The Dashboard's title size in px: a size of the classic typographic scale (Bringhurst, *The
Elements of Typographic Style*, section 3.1.1), well above the 13px Vega-Lite gives a Form's title,
so it reads as heading the whole. Which step is gestalt's own (ADR 0013)."""

SECTION_TITLE_SIZE = 18
"""A Section's title size in px: the step below ``TITLE_SIZE`` on the classic typographic scale
(Bringhurst, *The Elements of Typographic Style*, section 3.1.1), still above a Form's 13px, so
titles step down from the whole to its Sections to their parts. Which step is gestalt's own (ADR
0013)."""


PART_GAP = SPACING[3]
"""Space between two parts, in px: a step above the 16px between the rows of a stacked Form, such
as a bullet graph's, so each part reads as one Group: a step up the Spacing scale clears the 1.5
times that makes people group by proximity (Kubovy, Holcombe & Wagemans, "On the lawfulness of
grouping by proximity", 1998, via Wagemans et al., "A century of Gestalt psychology in visual
perception", 2012). The value is gestalt's own (ADR 0004, ADR 0013)."""

SECTION_GAP = SPACING[4]
"""Space between two rows of a Dashboard that holds Sections, in px: a step above ``PART_GAP``,
the space between the parts inside a Section, so each Section reads as one Group, by the same
proximity ratio (Kubovy, Holcombe & Wagemans, 1998, via Wagemans et al., 2012). The value is
gestalt's own (ADR 0004, ADR 0013)."""


def dashboard(*parts: TopLevel, title: str | None = None) -> alt.VConcatChart:
    """Several Forms shown together as one chart, most important first.

    gestalt juxtaposes the parts, Munzner's juxtapose (*Visualization Analysis and Design*, 2014,
    ch. 12), one to a row in the order given, so the first is read first, at the top left, as Few
    places what matters most (*Information Dashboard Design*, 2006). The parts' theme moves to the
    top, so the whole looks as each part did; parts drawn for one background share it, so the
    whole takes the first part's. A Dashboard given as a part is a Section: it takes a row of its
    own, its title a step smaller, set further apart from its neighbours than its parts are from
    each other. Sections nest one level deep. The Dashboard passes ``check()`` at the widths every
    Form is checked at (ADR 0006).
    """
    if not parts:
        raise ValueError("dashboard() arranges Forms: it was given none; pass at least one Form.")
    sections = [_sections(part) for part in parts]
    for number, (part, held) in enumerate(zip(parts, sections, strict=True), start=1):
        if form_of(part) is None and held is None:
            raise ValueError(
                f"dashboard() arranges Forms: part {number} is not a chart a Form or dashboard() "
                "drew; draw it with a Form."
            )
        if held:
            raise ValueError(
                f"dashboard() nests Sections one level deep: part {number} holds a Section of its "
                "own; pass that Section's parts here instead."
            )
    backgrounds = [_background(part) for part in parts]
    for number, background in enumerate(backgrounds[1:], start=2):
        if background != backgrounds[0]:
            raise ValueError(
                f"dashboard() draws for one background: part 1 was drawn for {backgrounds[0]} and "
                f"part {number} for {background}; draw every part after the same use_theme()."
            )
    config = parts[0].config
    rows = [
        _bare(part) if held is None else _section(part)
        for part, held in zip(parts, sections, strict=True)
    ]
    count = sum(held is not None for held in sections)
    chart = alt.vconcat(
        *rows, spacing=SECTION_GAP if count else PART_GAP, autosize=dict(layout.FIT)
    )
    chart.config = config
    chart.usermeta = {FORM_TAG: {"sections": count}}
    if title is not None:
        chart = chart.properties(title=alt.Title(title, fontSize=TITLE_SIZE))
    return verified(chart, "dashboard() draws only dashboards that pass check()")


def _bare[C: TopLevel](part: C) -> C:
    """A copy of ``part`` without its theme config, the tag naming its Form and its fit to the
    container, which a concatenation holds only at its top."""
    copy = cast(C, part.copy())
    copy.config = alt.Undefined
    copy.usermeta = alt.Undefined
    copy.autosize = alt.Undefined
    return copy


def _section(part: TopLevel) -> TopLevel:
    """A Dashboard made a Section: bare, as any part, with its title a step smaller, whether
    ``dashboard()`` set it or Altair did, and the rest of the title kept."""
    section = _bare(part)
    if isinstance(part.title, str):
        section.title = alt.Title(part.title, fontSize=SECTION_TITLE_SIZE)
    elif isinstance(part.title, alt.Title):
        section.title = part.title.copy()
        section.title.fontSize = SECTION_TITLE_SIZE
    return section


def _sections(part: TopLevel) -> int | None:
    """How many Sections ``part`` holds, from the tag ``dashboard()`` gives it, or ``None`` for a
    chart that is not a Dashboard."""
    usermeta = part.usermeta
    tag = usermeta.get(FORM_TAG) if isinstance(usermeta, dict) else None
    sections = tag.get("sections") if isinstance(tag, dict) else None
    return sections if isinstance(sections, int) else None


def _background(part: TopLevel) -> str:
    """The background ``part`` was drawn for: light or dark, as its Form's theme names it, or the
    color itself when it was changed with Altair."""
    color = layout.background(part.to_dict())
    return next((name for name, value in BACKGROUND_COLORS.items() if value == color), color)
