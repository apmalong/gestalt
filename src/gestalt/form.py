"""What every Form does with the chart it builds: verify it, and fall back or refuse (ADR 0006)."""

import os
import warnings
from typing import Any, cast

import altair as alt

from gestalt.check import Problem, check
from gestalt.errors import GestaltError
from gestalt.field_names import escaped
from gestalt.fields import FormName
from gestalt.layout import FIT
from gestalt.theme import TopLevel, active_look, themed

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


_PACKAGE = (os.path.dirname(__file__) + os.sep,)
"""How the paths of gestalt's own code start, written as Python writes them: ``Path`` would turn the
slashes of an import path on Windows, and match none."""


class FallbackWarning(UserWarning):
    """A Form drew a Fallback in place of the chart asked for; the message says why."""


class BankingWarning(UserWarning):
    """``lines()`` drew a chart too tall for its slopes to read well.

    The message gives the height that banks it.
    """


def warn(message: str, category: type[UserWarning]) -> None:
    """Warn at the line that called into gestalt, however deep in gestalt the warning is raised."""
    warnings.warn(message, category, skip_file_prefixes=_PACKAGE)


def verified[C: alt.TopLevelMixin, F: alt.TopLevelMixin](
    chart: C, refusal: str, fallback: F | None = None, instead: str = ""
) -> C | F:
    """``chart`` if it passes ``check()`` at ``WIDTHS``, or else its ``fallback``.

    The fallback must pass too, and comes with a ``FallbackWarning`` that gives ``refusal`` and
    ``instead``; without one that passes, a ``GestaltError`` gives ``refusal``. Both messages end
    with what ``check()`` found.
    """
    problems = check(chart, widths=WIDTHS)
    if not problems:
        return chart
    found = f"{refusal}: check() found {_described(problems)}"
    if fallback is not None and not check(fallback, widths=WIDTHS):
        warn(f"{found}. {instead}", FallbackWarning)
        return fallback
    raise GestaltError(f"{found}; change what it names.")


def checked[C: TopLevel](form: FormName, chart: C, title: str | None, kind: str) -> C:
    """``chart``, finished under its ``title`` as ``form`` draws it, if it passes ``check()``.

    If it does not, raises a ``GestaltError`` that says ``form`` draws only ``kind``, such as "bar
    charts", that do.
    """
    return verified(finished(chart, title, form), f"{form}() draws only {kind} that pass check()")


def fallen_back[F: alt.TopLevelMixin](fallback: F, refusal: str, instead: str) -> F:
    """``fallback``, with a ``FallbackWarning``, for a chart that could not be drawn at all.

    The warning gives ``refusal`` and ``instead``. If the fallback does not pass ``check()`` at
    ``WIDTHS``, a ``GestaltError`` gives ``refusal`` alone (ADR 0006).
    """
    if check(fallback, widths=WIDTHS):
        raise GestaltError(f"{refusal}.")
    warn(f"{refusal}. {instead}", FallbackWarning)
    return fallback


def too_many_colors(form: FormName, colored: list[Any]) -> str | None:
    """Why the series ``colored`` cannot each take a color of their own, or ``None`` if they can.

    The reader could not tell apart more categorical colors than the palette has. The reason starts
    a ``FallbackWarning``, which ``SMALL_MULTIPLES_INSTEAD`` ends with what to change.
    """
    look = active_look()
    if len(colored) <= len(look.colors):
        return None
    return (
        f"{form}() tells series apart by color: {len(colored)} series is more than the "
        f"{len(look.colors)} colors of the {look.background} palette"
    )


def require_colors(form: FormName, focus: list[Any]) -> None:
    """Refuse a ``focus`` of more series than colors: no Fallback puts it in Focus."""
    refusal = too_many_colors(form, focus)
    if refusal is not None:
        raise GestaltError(f"{refusal}; highlight fewer.")


def _described(problems: list[Problem]) -> str:
    """Each distinct rule broken, with what it involves, at most three."""
    seen = dict.fromkeys(map(named, problems))
    return "; ".join(list(seen)[:3])


def named(problem: Problem) -> str:
    """The rule ``problem`` breaks and what it involves, as every gestalt message names it."""
    return f"{problem.rule} ({', '.join(problem.items)})"


def finished[C: TopLevel](chart: C, title: str | None, form: FormName) -> C:
    """``chart`` as ``form`` returns it: themed for the active background, titled and tagged.

    The tag names ``form``, the Form that drew it, and every column name is escaped where Vega-Lite
    reads it as a field. The chart fits its container's width, as a combined chart does only when
    asked (ADR 0013).
    """
    themed_chart = themed(escaped(chart))
    tagged = cast(
        C, themed_chart.properties(usermeta={FORM_TAG: {"form": form}}, autosize=dict(FIT))
    )
    return tagged if title is None else cast(C, tagged.properties(title=title))


def plain(value: object) -> object:
    """``value`` as its Spec writes it.

    An Altair object, such as one a chart read back from its Spec holds (``alt.Chart.from_dict``),
    becomes the JSON it stands for; anything else is returned as it is.
    """
    return value.to_dict() if isinstance(value, alt.SchemaBase) else value


def form_of(chart: object) -> str | None:
    """The name of the Form that drew ``chart``, from the tag it carries.

    ``None`` for a chart no Form drew.
    """
    usermeta = plain(getattr(chart, "usermeta", alt.Undefined))
    if not isinstance(usermeta, dict):
        return None
    tag = usermeta.get(FORM_TAG)
    return tag.get("form") if isinstance(tag, dict) else None
