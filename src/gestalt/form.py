"""What every Form does with the chart it builds: verify it, and fall back or refuse (ADR 0006)."""

import warnings
from typing import cast

import altair as alt

from gestalt.check import Problem, check
from gestalt.theme import TopLevel, themed

WIDTHS = (390, 1280)
"""The container widths every Form is checked at: a phone and a desktop."""


class FallbackWarning(UserWarning):
    """A Form drew a Fallback in place of the chart asked for; the message says why."""


def verified[C: alt.TopLevelMixin, F: alt.TopLevelMixin](
    chart: C, refusal: str, fallback: F | None = None, instead: str = ""
) -> C | F:
    """``chart`` if it passes ``check()`` at ``WIDTHS``; else ``fallback``, with a
    ``FallbackWarning`` that gives ``refusal`` and ``instead``, if the fallback passes; else a
    ``ValueError`` with ``refusal``. Both messages end with what ``check()`` found."""
    problems = check(chart, widths=WIDTHS)
    if not problems:
        return chart
    found = f"{refusal}: check() found {_described(problems)}"
    if fallback is not None and not check(fallback, widths=WIDTHS):
        warnings.warn(f"{found}. {instead}", FallbackWarning, stacklevel=3)
        return fallback
    raise ValueError(f"{found}; change what it names.")


def fallen_back[F: alt.TopLevelMixin](fallback: F, refusal: str, instead: str) -> F:
    """``fallback``, for a chart that could not be drawn at all, with a ``FallbackWarning`` that
    gives ``refusal`` and ``instead``, if it passes ``check()`` at ``WIDTHS``; else a
    ``ValueError`` with ``refusal`` alone (ADR 0006)."""
    if check(fallback, widths=WIDTHS):
        raise ValueError(refusal)
    warnings.warn(f"{refusal} {instead}", FallbackWarning, stacklevel=3)
    return fallback


def _described(problems: list[Problem]) -> str:
    """Each distinct rule broken, with what it involves, at most three."""
    seen = dict.fromkeys(f"{p.rule} ({', '.join(p.items)})" for p in problems)
    return "; ".join(list(seen)[:3])


def finished[C: TopLevel](chart: C, title: str | None) -> C:
    """``chart`` carrying the theme for the active background and its title, if any."""
    themed_chart = themed(chart)
    return themed_chart if title is None else cast(C, themed_chart.properties(title=title))
