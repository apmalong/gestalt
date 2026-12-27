"""Read a Spec, size it to a width, and match its colors and ranges to what it draws."""

import re
from collections.abc import Iterator
from typing import Any, Literal, NamedTuple

import vl_convert

from gestalt.layout.drawing import converted, scene, without_aria
from gestalt.layout.scenegraph import item_fields, placed_marks, plot_area, view_name

CONCATS = ("vconcat", "hconcat", "concat")
"""The properties that hold the views of a concatenation."""

FIT = {"type": "fit-x", "contains": "padding"}
"""The ``autosize`` that fits a chart's whole width, axes, legends, titles and padding included,
inside its container. Vega-Lite asks for it on its own only for a single view or layer; a stack of
views fits when its Spec asks for it, since its parts share one width. Views side by side do not:
asked to fit, they are drawn 0px wide (ADR 0013)."""

DEFAULT_WIDTH = 600
"""The width, in px, a container-width chart is drawn at when no other is given: gestalt's own
choice, a common width for a chart in a page of text."""


class ValueColor(NamedTuple):
    """One drawn item of a mark that colors by a field.

    It holds the field's title, the item's value of it, and the color the item is drawn in.
    """

    field: str
    value: str
    color: str


def value_colors(spec: dict[str, Any], root: dict[str, Any]) -> list[ValueColor]:
    """The color of every item drawn by a line, bar, point or rule whose color encodes a field.

    Which field a mark colors by comes from the spec, matched to the drawing by the names
    Vega-Lite gives marks (``concat_1_layer_0_marks``). Colors are read from the drawing, so a
    scale the parts of a composition share is measured as drawn. Text is left out: a label takes
    its line's hue at text contrast on purpose (ADR 0005).
    """
    by_mark = _color_fields(spec, "", {})
    found = []
    for mark, _, _ in placed_marks(root):
        title = by_mark.get(str(mark.get("name", "")))
        if title is None or mark.get("role") != "mark":
            continue
        for item in mark.get("items", []):
            value, color = item_fields(item).get(title), _drawn_color(item)
            if value is not None and color is not None:
                found.append(ValueColor(title, value, color))
    return found


def _color_fields(spec: dict[str, Any], prefix: str, encoding: dict[str, Any]) -> dict[str, str]:
    """The title of the field each mark's color encodes, keyed by the mark's Vega name.

    A layer passes its encoding down to the views in it.
    """
    shared = {**encoding, **spec.get("encoding", {})}
    if "layer" in spec:
        return {
            name: title
            for i, view in enumerate(spec["layer"])
            for name, title in _color_fields(view, f"{prefix}layer_{i}_", shared).items()
        }
    for key in CONCATS:
        if key in spec:
            return {
                name: title
                for i, view in enumerate(spec[key])
                for name, title in _color_fields(view, f"{prefix}concat_{i}_", {}).items()
            }
    mark = spec.get("mark")
    kind = mark.get("type") if isinstance(mark, dict) else mark
    color = shared.get("color")
    if kind == "text" or not isinstance(color, dict) or "field" not in color:
        return {}
    title = color.get("title")
    return {f"{prefix}marks": str(title if isinstance(title, str) else color["field"])}


def _drawn_color(item: dict[str, Any]) -> str | None:
    """The color an item shows: its fill, or its stroke when it is drawn as an outline."""
    fill = item.get("fill")
    if isinstance(fill, str) and fill not in ("transparent", "none"):
        return fill
    stroke = item.get("stroke")
    return stroke if isinstance(stroke, str) else None


class Ranged(NamedTuple):
    """The range one view of a concatenation draws a channel over.

    It holds the view, named by where it sits (``view 2.1``), its place in Vega-Lite's names
    (``concat_1_concat_0_``), the channel, and the ends of its scale's domain, dates in ms.
    """

    view: str
    prefix: str
    channel: Literal["x", "y"]
    domain: tuple[float, float]


def shared_ranges(spec: dict[str, Any]) -> list[list[Ranged]]:
    """The views of the chart's concatenation that should draw a channel over one range.

    They are views of the same chart, the same marks other than text on the same x and y fields,
    unless a concatenation they sit in resolves the channel's scale as independent in its Spec, as a
    bullet graph does for its rows. Each group holds two or more views, on a continuous scale: a
    range of numbers or dates.
    """
    if not any(key in spec for key in CONCATS):
        return []
    domains = _domains(spec)
    groups: dict[tuple[str, _Drawing], list[Ranged]] = {}
    for prefix, leaf, independent in _leaves(spec, "", frozenset()):
        for channel in ("x", "y"):
            names = [name for name in _scale_names(prefix, channel) if name in domains]
            if names and channel not in independent:
                ranged = Ranged(view_name(prefix), prefix, channel, domains[names[0]])
                groups.setdefault((channel, _drawing(leaf, {})), []).append(ranged)
    return [group for group in groups.values() if len(group) > 1]


def _leaves(
    spec: dict[str, Any], prefix: str, independent: frozenset[str]
) -> Iterator[tuple[str, dict[str, Any], frozenset[str]]]:
    """Each view that is not itself a concatenation, with its place in Vega-Lite's names.

    With it come the channels a concatenation it sits in resolves as independent.
    """
    for key in CONCATS:
        if key in spec:
            scales = spec.get("resolve", {}).get("scale", {})
            held = independent | {c for c, how in scales.items() if how == "independent"}
            for i, child in enumerate(spec[key]):
                yield from _leaves(child, f"{prefix}concat_{i}_", held)
            return
    yield prefix, spec, independent


class _Drawing(NamedTuple):
    """What a view draws, to tell one chart from another.

    That is its marks, and the fields on its x and y as ``(channel, field)``.
    """

    marks: frozenset[str]
    fields: frozenset[tuple[str, str]]


def _drawing(spec: dict[str, Any], encoding: dict[str, Any]) -> _Drawing:
    """What ``spec`` draws, each layer taking its parent's encoding.

    Text is left out: one line chart names its lines at their ends and another in a legend, and they
    are still one chart.
    """
    shared = {**encoding, **spec.get("encoding", {})}
    marks: set[str] = set()
    fields: set[tuple[str, str]] = set()
    mark = spec.get("mark")
    kind = mark if isinstance(mark, str) else str(mark.get("type")) if mark else None
    if kind is not None and kind != "text":
        marks.add(kind)
        fields |= {
            (c, str(shared[c]["field"]))
            for c in ("x", "y")
            if isinstance(shared.get(c), dict) and "field" in shared[c]
        }
    for child in [*spec.get("layer", []), *([spec["spec"]] if "spec" in spec else [])]:
        drawn = _drawing(child, shared)
        marks |= drawn.marks
        fields |= drawn.fields
    return _Drawing(frozenset(marks), frozenset(fields))


def _scale_names(prefix: str, channel: str) -> list[str]:
    """The names of the scales a view at ``prefix`` may draw ``channel`` with.

    Its own comes first, then each concatenation's it sits in that shares it.
    """
    steps = re.findall(r"concat_\d+_", prefix)
    return ["".join(steps[:k]) + channel for k in range(len(steps), -1, -1)]


_CONTINUOUS = frozenset({"linear", "log", "pow", "sqrt", "symlog", "time", "utc"})
"""Vega's scale types that map a range of numbers or dates, not a set of names."""


def _domains(spec: dict[str, Any]) -> dict[str, tuple[float, float]]:
    """The ends of each continuous scale's domain, by the scale's name.

    Vega computes a domain from the data, and draws each as a text item, since a scenegraph holds no
    scales. A scale's padding is left out: Vega widens a domain by a number of px, which spans more
    of the data on a shorter plot, so two plots of one range would measure apart by their sizes
    alone.
    """
    vega = converted(vl_convert.vegalite_to_vega, without_aria(spec))
    scales = [s for s in vega.get("scales", []) if s.get("type", "linear") in _CONTINUOUS]
    for scale in scales:
        scale.pop("padding", None)
    names = [scale["name"] for scale in scales]
    vega["marks"] = [
        *vega.get("marks", []),
        *(
            {
                "type": "text",
                "name": f"gestalt_domain_{name}",
                "encode": {
                    "enter": {
                        "text": {
                            "signal": f"(+domain('{name}')[0]) + '|' + (+peek(domain('{name}')))"
                        }
                    }
                },
            }
            for name in names
        ),
    ]
    found: dict[str, tuple[float, float]] = {}
    for mark, _, _ in placed_marks(converted(vl_convert.vega_to_scenegraph, vega)["scenegraph"]):
        name = str(mark.get("name", ""))
        if name.startswith("gestalt_domain_") and mark.get("items"):
            low, high = str(mark["items"][0].get("text", "")).split("|")
            found[name.removeprefix("gestalt_domain_")] = (float(low), float(high))
    return found


def plot_size(spec: dict[str, Any], width: int) -> tuple[float, float]:
    """The width and height in px of the plot area of a chart drawn in one view.

    The chart is drawn in a container ``width`` px wide.
    """
    plot = plot_area(scene(fitted(spec, width)))
    return plot.x2 - plot.x1, plot.y2 - plot.y1


def fills_container(spec: Any) -> bool:
    """Whether the chart, or any view in it, takes its width from its container."""
    if isinstance(spec, dict):
        return spec.get("width") == "container" or any(fills_container(v) for v in spec.values())
    if isinstance(spec, list):
        return any(fills_container(v) for v in spec)
    return False


def facets(spec: Any) -> list[dict[str, Any]]:
    """Every faceted chart in a spec, wherever it is composed.

    That is one with a ``facet``, or a ``row``, ``column`` or ``facet`` encoding.
    """
    if isinstance(spec, list):
        return [f for item in spec for f in facets(item)]
    if not isinstance(spec, dict):
        return []
    encoding = spec.get("encoding", {})
    faceted = "facet" in spec or any(c in encoding for c in ("row", "column", "facet"))
    parts = [spec[k] for k in ("spec", "layer", *CONCATS) if k in spec]
    return ([spec] if faceted else []) + facets(parts)


def at_width(spec: Any, width: int) -> Any:
    """``spec`` with every width taken from the container set to ``width`` px."""
    if isinstance(spec, dict):
        return {
            k: width if k == "width" and v == "container" else at_width(v, width)
            for k, v in spec.items()
        }
    if isinstance(spec, list):
        return [at_width(v, width) for v in spec]
    return spec


def fitted(spec: dict[str, Any], width: int) -> dict[str, Any]:
    """``spec`` drawn in a container ``width`` px wide, as a page draws it.

    Every width taken from the container is set to ``width``, and a single view or layer with no
    ``autosize`` of its own fitted whole inside it, as Vega-Lite fits one by default. A stack of
    views fits only if its Spec asks to (``FIT``).
    """
    fits = spec.get("width") == "container" and "autosize" not in spec
    sized = at_width(spec, width)
    return {"autosize": dict(FIT), **sized} if fits else sized


def background(spec: dict[str, Any]) -> str:
    """The color a chart is drawn on: its own background, its config's, or Vega's white."""
    return str(spec.get("background", spec.get("config", {}).get("background", "white")))
