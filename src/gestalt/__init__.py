"""Principled data visualization on Altair / Vega-Lite.

Importing the package registers the ``gestalt`` theme with Altair; call
:func:`use_theme` to enable it.
"""

from gestalt.bullet import bullet
from gestalt.check import Problem, check
from gestalt.focus import focus
from gestalt.form import FallbackWarning
from gestalt.lines import lines
from gestalt.sparkline import sparkline
from gestalt.theme import DARK_THEME_NAME, THEME_NAME, theme_config, use_theme

__all__ = [
    "DARK_THEME_NAME",
    "FallbackWarning",
    "THEME_NAME",
    "Problem",
    "bullet",
    "check",
    "focus",
    "lines",
    "sparkline",
    "theme_config",
    "use_theme",
]
