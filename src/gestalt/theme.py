"""A base Altair theme that applies the data-ink rules.

Tufte: maximize the data-ink ratio, so remove the chart frame, gridlines and tick marks.
Few: use muted gray for everything that is not data, so the data stands out.
Ware: keep text and axes low in contrast, and save color for meaning.
Okabe & Ito, viridis and ColorBrewer: categories and quantities get color-blind-safe colors by
default (ADR 0001).
"""

from dataclasses import dataclass
from functools import partial
from typing import cast

import altair as alt

from gestalt.palettes import (
    BACKGROUND_COLORS,
    CONTEXT_GRAY,
    Background,
    categorical,
    diverging,
    highlight,
    sequential,
)

type TopLevel = alt.Chart | alt.LayerChart | alt.FacetChart | alt.VConcatChart
"""The charts a Form returns."""

THEME_NAME = "gestalt"
"""The name gestalt's theme for a light background is registered under in Altair:
``use_theme()`` enables it."""
DARK_THEME_NAME = "gestalt-dark"
"""The name gestalt's theme for a dark background is registered under in Altair:
``use_theme(dark=True)`` enables it."""

INK: dict[Background, str] = {"light": "#333333", "dark": "#e0e0e0"}
"""Text and the data's default mark color for each background: near-black on light, near-white on
dark. Each is softer than pure black or white, because maximum luminance contrast makes text glare
and vibrate against its background (Ware, *Information Visualization: Perception for Design*)."""

UNCOLORED = frozenset({CONTEXT_GRAY.lower(), *(ink.lower() for ink in INK.values())})
"""Colors that tell no value apart, in lower case: Context gray and the ink of either background.
A value drawn in them has no color of its own (ADR 0013)."""
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"

GRID_OPACITY = 0.3
"""Opacity of a Form's gridlines and guide lines over Context gray: light enough to recede behind
the data, as Few asks of any gridline (*Show Me the Numbers*, 2nd ed., 2012); gestalt's own."""
SPACING = (4, 8, 16, 32, 64)
"""The Spacing scale, in px. Things in one Group sit one step apart; separate Groups at least the
next step up. Each step doubles the one before, so a step up always clears the 1.5 times that
makes people group by proximity: Kubovy, Holcombe & Wagemans, "On the lawfulness of grouping by
proximity" (1998), via Wagemans et al., "A century of Gestalt psychology in visual perception"
(2012). The values themselves are gestalt's own choice (ADR 0004)."""


def theme_config(dark: bool = False) -> alt.theme.ThemeConfig:
    """Return the theme's Vega-Lite config for the light or dark background."""
    background: Background = "dark" if dark else "light"
    ink = INK[background]
    ramp = list(sequential(dark).colors)
    ranges: alt.theme.RangeConfigKwds = {
        "category": list(categorical(dark).colors),
        "ramp": ramp,
        "heatmap": ramp,  # Vega-Lite colors quantitative rect marks from this, not from ramp
        # A plain list would give ordinal levels the first stops only; a scheme makes Vega sample
        # them evenly inside the ramp. Vega-Lite's schema accepts a scheme of colors here, but
        # Altair's typed config leaves that form out.
        "ordinal": {"scheme": ramp},  # type: ignore[typeddict-item]
        "diverging": list(diverging(dark).colors),
    }
    return {
        "config": {
            "background": BACKGROUND_COLORS[background],
            "font": FONT,
            "view": {"stroke": None},  # no chart frame
            "axis": {
                "grid": False,
                "ticks": False,
                "domainColor": CONTEXT_GRAY,
                "labelColor": CONTEXT_GRAY,
                "titleColor": CONTEXT_GRAY,
                "titleFontWeight": "normal",
                "labelPadding": SPACING[0],  # axis labels sit one step from their plot area
            },
            "legend": {
                "labelColor": CONTEXT_GRAY,
                "titleColor": CONTEXT_GRAY,
                "titleFontWeight": "normal",
                # A legend's title and entries sit one step apart, in one Group; the legend
                # stands a Group step clear of the plot (ADR 0004).
                "titlePadding": SPACING[0],
                "labelOffset": SPACING[0],
                "rowPadding": SPACING[0],
                "columnPadding": SPACING[1],
                "offset": SPACING[2],
            },
            # A facet names each Panel in ink at its start, as gestalt's own small multiples do,
            # and titles the field it splits by as an axis is titled. A row's name reads across,
            # at the top of its row, rather than turned up its side. gestalt's own choices.
            "header": {
                "labelColor": ink,
                "labelAnchor": "start",
                "titleAnchor": "start",
                "titleColor": CONTEXT_GRAY,
                "titleFontWeight": "normal",
            },
            "headerRow": {  # a row's start is its bottom: its end is the top
                "labelAngle": 0,
                "labelAnchor": "end",
                "labelAlign": "left",
                "labelBaseline": "top",
                "titleAnchor": "end",
            },
            "title": {"color": ink, "anchor": "start", "fontWeight": "normal"},
            "mark": {"color": ink},
            "text": {"color": ink},  # a text mark takes its own default, black, over the mark's
            "range": ranges,
        }
    }


alt.theme.register(THEME_NAME, enable=False)(theme_config)
alt.theme.register(DARK_THEME_NAME, enable=False)(partial(theme_config, dark=True))


def active_background() -> Background:
    """The Background of the gestalt theme now enabled: dark for ``gestalt-dark``, else light."""
    return "dark" if alt.theme.active == DARK_THEME_NAME else "light"


@dataclass(frozen=True)
class Look:
    """The colors gestalt draws in on one background."""

    background: Background

    @property
    def dark(self) -> bool:
        """Whether the background is the dark one."""
        return self.background == "dark"

    @property
    def paper(self) -> str:
        """The background's own color."""
        return BACKGROUND_COLORS[self.background]

    @property
    def ink(self) -> str:
        """The color of text and of marks that carry no color of their own."""
        return INK[self.background]

    @property
    def highlight(self) -> str:
        """The Highlight."""
        return highlight(self.dark)

    @property
    def colors(self) -> tuple[str, ...]:
        """The categorical palette's colors."""
        return categorical(self.dark).colors


def active_look() -> Look:
    """The colors of the gestalt theme now enabled."""
    return Look(active_background())


def use_theme(dark: bool = False) -> None:
    """Enable the gestalt theme, light or dark, for every chart made afterward.

    Vega charts cannot follow the page's dark-mode setting, so the choice is explicit.
    """
    alt.theme.enable(DARK_THEME_NAME if dark else THEME_NAME)


def themed[C: TopLevel](chart: C) -> C:
    """A copy of ``chart`` carrying the gestalt theme's config for the active background.

    The chart then looks the same wherever it is shown or saved, with or without ``use_theme()``.
    """
    copy = cast(C, chart.copy())
    config = theme_config(active_look().dark)["config"]
    copy.config = alt.Config.from_dict(dict(config))
    return copy
