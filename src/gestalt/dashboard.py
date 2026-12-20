"""Dashboards: Forms that gestalt arranges into one Spec, in the order of importance their maker
gives (ADR 0013)."""

from typing import cast

import altair as alt

from gestalt import layout
from gestalt.form import form_of, verified
from gestalt.layout import FIT
from gestalt.palettes import BACKGROUND_COLORS
from gestalt.theme import SPACING, TopLevel

TITLE_SIZE = 21
"""The Dashboard's title size in px: a size of the classic typographic scale (Bringhurst, *The
Elements of Typographic Style*, section 3.1.1), well above the 13px Vega-Lite gives a Form's title,
so it reads as heading the whole. Which step is gestalt's own (ADR 0013)."""


def dashboard(*parts: TopLevel, title: str | None = None) -> alt.VConcatChart:
    """Several Forms shown together as one chart, most important first.

    gestalt juxtaposes the parts, Munzner's juxtapose (*Visualization Analysis and Design*, 2014,
    ch. 12), one to a row in the order given, so the first is read first, at the top left, as Few
    places what matters most (*Information Dashboard Design*, 2006). The parts' theme moves to the
    top, so the whole looks as each part did; parts drawn for one background share it, so the
    whole takes the first part's. The Dashboard passes ``check()`` at the widths every Form is
    checked at (ADR 0006).
    """
    if not parts:
        raise ValueError("dashboard() arranges Forms: it was given none; pass at least one Form.")
    for number, part in enumerate(parts, start=1):
        if form_of(part) is None:
            raise ValueError(
                f"dashboard() arranges Forms: part {number} is not a chart a Form drew; draw it "
                "with a Form."
            )
    backgrounds = [_background(part) for part in parts]
    for number, background in enumerate(backgrounds[1:], start=2):
        if background != backgrounds[0]:
            raise ValueError(
                f"dashboard() draws for one background: part 1 was drawn for {backgrounds[0]} and "
                f"part {number} for {background}; draw every part after the same use_theme()."
            )
    config = parts[0].config
    rows = [_bare(part) for part in parts]
    chart = alt.vconcat(*rows, spacing=SPACING[2], autosize=dict(FIT))
    chart.config = config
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


def _background(part: TopLevel) -> str:
    """The background ``part`` was drawn for: light or dark, as its Form's theme names it, or the
    color itself when it was changed with Altair."""
    color = layout.background(part.to_dict())
    return next((name for name, value in BACKGROUND_COLORS.items() if value == color), color)
