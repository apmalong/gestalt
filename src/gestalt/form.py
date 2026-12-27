"""What every Form does with the chart it builds: verify it, and fall back or refuse (ADR 0006)."""

import warnings
from typing import Any, Literal, cast

import altair as alt

from gestalt.check import Problem, check
from gestalt.errors import GestaltError
from gestalt.field_names import escaped
from gestalt.layout import FIT
from gestalt.palettes import categorical
from gestalt.theme import TopLevel, active_background, themed

FormName = Literal["lines", "bars", "dots", "scatter", "slope", "histogram", "bullet"]
"""The name each Form tags its Spec with."""
FORM_TAG = "gestalt"
"""The key in a Spec's ``usermeta`` under which a Form names itself, and a Dashboard counts its
Sections, so a part of a Dashboard is recognised the same way from Python and from the command
line (ADR 0013)."""

WIDTHS = (390, 1280)
"""The container widths every Form is checked at: a phone and a desktop."""
HEIGHT = 300
"""The height in px of a plot whose height does not follow from its rows, as that of horizontal
bars does; one height, so Forms of different kinds sit beside each other. gestalt's own
choice: tall enough for five End labels to clear each other with room to spare, short enough to sit
beside text."""


SMALL_MULTIPLES_INSTEAD = (
    "gestalt drew small multiples instead; pass small_multiples=True to ask for this, or draw "
    "fewer series."
)
"""What a ``FallbackWarning`` says a Form drew for more series than colors (ADR 0006, 0007)."""


class FallbackWarning(UserWarning):
    """A Form drew a Fallback in place of the chart asked for; the message says why."""


class BankingWarning(UserWarning):
    """``lines()`` drew a chart too tall for its slopes to read well; the message gives the
    height that banks it."""


def verified[C: alt.TopLevelMixin, F: alt.TopLevelMixin](
    chart: C, refusal: str, fallback: F | None = None, instead: str = ""
) -> C | F:
    """``chart`` if it passes ``check()`` at ``WIDTHS``; else ``fallback``, with a
    ``FallbackWarning`` that gives ``refusal`` and ``instead``, if the fallback passes; else a
    ``GestaltError`` with ``refusal``. Both messages end with what ``check()`` found."""
    problems = check(chart, widths=WIDTHS)
    if not problems:
        return chart
    found = f"{refusal}: check() found {_described(problems)}"
    if fallback is not None and not check(fallback, widths=WIDTHS):
        warnings.warn(f"{found}. {instead}", FallbackWarning, stacklevel=3)
        return fallback
    raise GestaltError(f"{found}; change what it names.")


def fallen_back[F: alt.TopLevelMixin](fallback: F, refusal: str, instead: str) -> F:
    """``fallback``, for a chart that could not be drawn at all, with a ``FallbackWarning`` that
    gives ``refusal`` and ``instead``, if it passes ``check()`` at ``WIDTHS``; else a
    ``GestaltError`` with ``refusal`` alone (ADR 0006)."""
    if check(fallback, widths=WIDTHS):
        raise GestaltError(refusal)
    warnings.warn(f"{refusal} {instead}", FallbackWarning, stacklevel=3)
    return fallback


def too_many_colors(form: str, colored: list[Any], highlighted: bool) -> str | None:
    """Why the series ``colored`` cannot each take a categorical color of their own, or ``None``
    if they can: the reader could not tell apart more than the palette has. With a Focus
    (``highlighted``) it is a refusal that says to highlight fewer; without one it is the start
    of a ``FallbackWarning``, which ``SMALL_MULTIPLES_INSTEAD`` ends with what to change."""
    background = active_background()
    palette = categorical(background == "dark").colors
    if len(colored) <= len(palette):
        return None
    found = (
        f"{form}() tells series apart by color: {len(colored)} series is more than the "
        f"{len(palette)} colors of the {background} palette"
    )
    return f"{found}; highlight fewer." if highlighted else f"{found}."


def _described(problems: list[Problem]) -> str:
    """Each distinct rule broken, with what it involves, at most three."""
    seen = dict.fromkeys(map(named, problems))
    return "; ".join(list(seen)[:3])


def named(problem: Problem) -> str:
    """The rule ``problem`` breaks and what it involves, as every gestalt message names it."""
    return f"{problem.rule} ({', '.join(problem.items)})"


def finished[C: TopLevel](chart: C, title: str | None, form: FormName) -> C:
    """``chart`` carrying the theme for the active background, its title, if any, and a tag
    naming ``form``, the Form that drew it, with every column name escaped where Vega-Lite reads it
    as a field. It fits its container's width, as a combined chart does only when asked (ADR
    0013)."""
    themed_chart = themed(escaped(chart))
    tagged = cast(
        C, themed_chart.properties(usermeta={FORM_TAG: {"form": form}}, autosize=dict(FIT))
    )
    return tagged if title is None else cast(C, tagged.properties(title=title))


def plain(value: object) -> object:
    """``value`` as its Spec writes it: an Altair object, such as one a chart read back from its
    Spec holds (``alt.Chart.from_dict``), becomes the JSON it stands for; anything else is
    returned as it is."""
    return value.to_dict() if isinstance(value, alt.SchemaBase) else value


def form_of(chart: object) -> str | None:
    """The name of the Form that drew ``chart``, from the tag it carries, or ``None`` for a chart
    no Form drew."""
    usermeta = plain(getattr(chart, "usermeta", alt.Undefined))
    if not isinstance(usermeta, dict):
        return None
    tag = usermeta.get(FORM_TAG)
    return tag.get("form") if isinstance(tag, dict) else None
