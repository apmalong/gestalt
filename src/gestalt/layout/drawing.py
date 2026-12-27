"""Draw a Spec with vl-convert, as the Vega scenegraph the layout is read from (ADR 0004)."""

from collections.abc import Callable
from typing import Any

import vl_convert


class UndrawableError(ValueError):
    """vl-convert could not draw a Spec; the message is vl-convert's own."""


def converted[T](convert: Callable[[Any], T], spec: dict[str, Any]) -> T:
    """What ``convert``, a function of vl-convert, makes of ``spec``.

    vl-convert raises a plain ``ValueError`` for a Spec it cannot draw; it is raised as an
    ``UndrawableError``, which tells it from an error in gestalt.
    """
    try:
        return convert(spec)
    except ValueError as failure:
        raise UndrawableError(str(failure)) from failure


def scene(spec: dict[str, Any]) -> dict[str, Any]:
    """The Vega scenegraph of a Vega-Lite spec, drawn with every ``aria`` setting removed.

    Marks are told apart through the descriptions Vega-Lite writes for screen readers, which
    ``aria: false`` turns off; the layout does not change.
    """
    return scene_and_width(spec)[0]


def scene_and_width(spec: dict[str, Any]) -> tuple[dict[str, Any], float]:
    """The scenegraph of a Vega-Lite spec, as ``scene`` draws it, and its width in px.

    The width is that of the whole drawing, axes, legends, titles and padding included.
    """
    result = converted(vl_convert.vegalite_to_scenegraph, without_aria(spec))
    root: dict[str, Any] = result["scenegraph"]
    return root, float(result["width"])


def without_aria(spec: Any) -> Any:
    """``spec`` with every ``aria`` setting removed."""
    if isinstance(spec, dict):
        return {k: without_aria(v) for k, v in spec.items() if k != "aria"}
    if isinstance(spec, list):
        return [without_aria(v) for v in spec]
    return spec
