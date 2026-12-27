"""Principled data visualization on Altair / Vega-Lite.

Importing the package registers the ``gestalt`` theme with Altair; call
:func:`use_theme` to enable it.
"""

from gestalt.bars import bars
from gestalt.bullet import bullet
from gestalt.check import Problem, check
from gestalt.dashboard import dashboard
from gestalt.dots import dots
from gestalt.errors import GestaltError
from gestalt.form import BankingWarning, FallbackWarning
from gestalt.histogram import histogram
from gestalt.lines import lines
from gestalt.scatter import scatter
from gestalt.slope import slope
from gestalt.theme import DARK_THEME_NAME, THEME_NAME, theme_config, use_theme

__all__ = [
    "BankingWarning",
    "DARK_THEME_NAME",
    "FallbackWarning",
    "GestaltError",
    "THEME_NAME",
    "Problem",
    "bars",
    "bullet",
    "check",
    "dashboard",
    "dots",
    "histogram",
    "lines",
    "scatter",
    "slope",
    "theme_config",
    "use_theme",
]
