"""A base Altair theme that applies the data-ink rules.

Tufte: maximize the data-ink ratio, so remove the chart frame, gridlines and tick marks.
Few: use muted gray for everything that is not data, so the data stands out.
Ware: keep text and axes low in contrast, and save color for meaning.
"""

import altair as alt

from gestalt.palettes import CONTEXT_GRAY, categorical

THEME_NAME = "gestalt"

INK = "#333333"  # text and the data's default mark color
MUTED = CONTEXT_GRAY  # axes, labels and other non-data elements
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"


def theme_config() -> alt.theme.ThemeConfig:
    """Return the theme's Vega-Lite config."""
    return {
        "config": {
            "background": "white",
            "font": FONT,
            "view": {"stroke": None},  # no chart frame
            "axis": {
                "grid": False,
                "ticks": False,
                "domainColor": MUTED,
                "labelColor": MUTED,
                "titleColor": MUTED,
                "titleFontWeight": "normal",
                "labelPadding": 4,
            },
            "legend": {
                "labelColor": MUTED,
                "titleColor": MUTED,
                "titleFontWeight": "normal",
            },
            "title": {"color": INK, "anchor": "start", "fontWeight": "normal"},
            "mark": {"color": INK},
            "range": {"category": list(categorical().colors)},
        }
    }


alt.theme.register(THEME_NAME, enable=False)(theme_config)


def use_theme() -> None:
    """Enable the gestalt theme for every chart made afterward."""
    alt.theme.enable(THEME_NAME)
