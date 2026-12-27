"""Check a palette against the color rules (ADR 0001) or a chart against the layout rules (0004)."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Any, Literal

import altair as alt
from coloraide import Color

from gestalt import layout
from gestalt.errors import GestaltError
from gestalt.palettes import BACKGROUND_COLORS, Kind, Palette
from gestalt.theme import UNCOLORED

Vision = Literal["protan", "deutan", "tritan"]
Rule = Literal[
    "contrast",
    "color-blind separation",
    "lightness order",
    "arm balance",
    "overlap",
    "label proximity",
    "panel alignment",
    "gutter",
    "label contrast",
    "legend order",
    "shared scales",
    "shared ranges",
    "panel height",
    "range frame",
    "fits its container",
    "section gap",
    "one color per value",
]

MIN_CONTRAST = 3.0  # WCAG 2.1, success criterion 1.4.11 (non-text contrast)
MIN_TEXT_CONTRAST = 4.5  # WCAG 2.1, success criterion 1.4.3 (contrast of text), ADR 0005
MIN_SEPARATION = 10.0  # CIEDE2000 ΔE between categorical colors and diverging ends (ADR 0001)
MIN_PROXIMITY = 1.5  # Gestalt proximity, for labels and for gutters (ADR 0004)
MAX_MISALIGNMENT = 1.0  # px between edges that Panels should share: gestalt's own (ADR 0004)
MAX_OVERFLOW = 1.0  # px a chart may run past its container: gestalt's own, as for alignment
MAX_FRAME_GAP = 1.0  # px between a range frame's end and the data's: gestalt's own (ADR 0009)
MIN_PANEL_HEIGHT = 24  # px; Heer, Kong & Agrawala, "Sizing the horizon" (2009)
MAX_ARM_IMBALANCE = 5.0  # CIELAB L* between mirrored stops of a diverging ramp (ADR 0001)

# Machado, Oliveira & Fernandes (2009) for red-green deficiencies; Brettel, Viénot & Mollon (1997)
# for tritanopia, which Machado's model handles less well. Full severity.
_SIMULATION: dict[Vision, str] = {"protan": "machado", "deutan": "machado", "tritan": "brettel"}


@dataclass(frozen=True)
class Problem:
    """One rule a palette or chart breaks: what is involved, the measured value and the threshold.

    A palette problem names its ``colors``; ``vision`` names the simulated color-vision deficiency
    for a color-blind separation problem. A layout problem names its ``items`` (such as
    ``"label 'East'"``; for legend order, the legend's labels in the order they should come; for
    shared scales, the channel, measured as 1 against a threshold of 0) and
    the container ``width`` it was measured at, or ``None`` for a chart of fixed size or a rule
    that does not depend on the width; its ``colors`` are empty.
    """

    rule: Rule
    colors: tuple[str, ...]
    measured: float
    threshold: float
    vision: Vision | None = None
    items: tuple[str, ...] = ()
    width: int | None = None


def check(
    subject: Palette | alt.TopLevelMixin, widths: int | Sequence[int] = layout.DEFAULT_WIDTH
) -> list[Problem]:
    """Return every rule the palette or chart breaks; an empty list means it passes.

    A chart is drawn by Vega (through vl-convert) and measured. One whose width is
    ``"container"``, at its top or in its views, is drawn in a container of each of ``widths`` px
    (``layout.DEFAULT_WIDTH`` by default) as a page draws it (``layout.fitted``), and held to
    fitting it; any other chart is drawn at its own size. Legend order does not
    depend on the width, so it is measured on the first drawing only and reported with ``width``
    ``None``; so is panel height, since a Panel's height does not change with the width, and shared
    scales, which is read from the spec.
    """
    if isinstance(subject, Palette):
        return _RULES[subject.kind](subject)
    spec = subject.to_dict()
    if not layout.fills_container(spec):
        sizes: list[int | None] = [None]
    else:
        sizes = [widths] if isinstance(widths, int) else list(widths)
    drawings = [(w, spec if w is None else layout.fitted(spec, w)) for w in sizes]
    scenes = [(w, drawn, *layout.scene_and_width(drawn)) for w, drawn in drawings]
    problems = [
        p for w, drawn, root, extent in scenes for p in _layout(drawn, root, w) + _fit(extent, w)
    ]
    # Line ends sit at the same heights at every width: legend order is measured once.
    first = scenes[0][2]
    once = _legend_order(first) + _panel_heights(first) + _shared_scales(spec)
    once += _shared_ranges(scenes[0][1])
    return problems + once + _one_color(spec, first)


def _layout(spec: dict[str, Any], root: dict[str, Any], width: int | None) -> list[Problem]:
    """The layout rules one drawing of the chart breaks.

    Overlap: no text label may cover another label, or a data mark other than the one it names, a
    principle of name placement from Imhof, "Positioning names on maps" (1975), via Christensen,
    Marks & Shieber, "An empirical study of algorithms for point-feature label placement" (1995).

    Label proximity: a label must sit at least 1.5 times nearer the mark it names than any other
    mark, or the reader groups it with the wrong one. Grouping follows the ratio of competing
    distances, and past about 1.5 it almost never goes to the farther one: Kubovy, Holcombe &
    Wagemans, "On the lawfulness of grouping by proximity" (1998), via Wagemans et al., "A
    century of Gestalt psychology in visual perception" (2012). The ratio was measured on dot
    lattices; applying it to labels is gestalt's extrapolation (ADR 0004).

    Panel alignment: Panels side by side share their top edge, where a row is read from, and
    Panels one above the other their left and right edges, within 1px, so their axes line up:
    Wilke, *Fundamentals of Data Visualization* (2019), section 21.2. Panels side by side may
    differ in height, since each Form sizes its own (ADR 0004, as amended). The 1px is gestalt's
    own choice.

    Gutter: the empty band between two neighbouring Panels must be at least 1.5 times the widest
    spacing inside a Panel (between its plot area and its axis labels), so each Panel reads as one
    group and the set as separate Panels: the same proximity ratio (ADR 0004). Alignment alone
    does not group (Bae & Watson, "Reinforcing visual grouping cues to communicate complex
    informational structure", 2014).

    Label contrast: a text label must stand at least 4.5:1 against the background, the WCAG 2.1
    minimum for text (success criterion 1.4.3; ADR 0005).
    """
    found, marks = layout.labels(root), layout.shapes(root)
    pairs = [(a, b.name, depth) for a, b, depth in layout.overlaps(found)]
    pairs += [(label, mark.name, px) for label, mark, px in layout.coverings(found, marks)]
    problems = [
        _problem("overlap", (label.name, other), _px(px), 0, width) for label, other, px in pairs
    ]
    problems += [
        _problem("label proximity", (label.name, mark.name), round(ratio, 2), MIN_PROXIMITY, width)
        for label, mark, ratio in layout.strays(found, marks, MIN_PROXIMITY)
    ]
    background = _readable(layout.background(spec))
    for label in found:
        ratio = _painted(label, background).contrast(background, method="wcag21")
        if ratio < MIN_TEXT_CONTRAST:
            problems.append(
                _problem("label contrast", (label.name,), round(ratio, 2), MIN_TEXT_CONTRAST, width)
            )
    return (
        problems
        + _panel_problems(root, width)
        + _range_frames(root, width)
        + _section_gaps(layout.views(root), width)
    )


def _section_gaps(views: Sequence[layout.View], width: int | None) -> list[Problem]:
    """Section gap: views that hold views of their own sit wider apart than the views inside them.

    In a concatenation whose views hold views of their own, such as a Dashboard with Sections or
    with a stacked Form among its parts, the space between two views is at least 1.5 times the
    widest space between the views inside any one of them, so each reads as one Group: the proximity
    ratio of Kubovy, Holcombe & Wagemans (1998), via Wagemans et al. (2012), applied to views as
    gestalt's extrapolation (ADR 0004, ADR 0013). Views laid out in a grid are not measured.
    Vega-Lite spaces every concatenation 20px apart by default, so a concatenation of concatenations
    built by hand needs a wider ``spacing`` at its top.
    """
    inside = max((space for view in views for *_, space in layout.gaps(view.views)), default=0.0)
    problems = [
        _problem("section gap", (a.name, b.name), round(space / inside, 2), MIN_PROXIMITY, width)
        for a, b, space in layout.gaps(views)
        if inside > 0 and space < MIN_PROXIMITY * inside
    ]
    return problems + [p for view in views for p in _section_gaps(view.views, width)]


def _fit(extent: float, width: int | None) -> list[Problem]:
    """Fits its container: a chart that fills its container is drawn no wider than it.

    A chart that takes its width from its container is drawn no wider than it, axes, legends and
    titles included, so the reader never scrolls across to see all of it, as WCAG 2.1 asks of text
    (success criterion 1.4.10, reflow; it exempts content that needs a two-dimensional layout, such
    as charts, so holding charts to it is gestalt's own choice). A chart of its own size is not held
    to it. The 1px allowed is gestalt's own. Vega-Lite fits a single view to its container by
    default; a stack of views fits only when its Spec asks to, with ``autosize: {"type": "fit-x",
    "contains": "padding"}`` (ADR 0013).
    """
    if width is None or extent <= width + MAX_OVERFLOW:
        return []
    return [_problem("fits its container", ("chart",), _px(extent), width, width)]


def _range_frames(root: dict[str, Any], width: int | None) -> list[Problem]:
    """Range frame: a range frame runs from the data's lowest value to its highest.

    It does so within 1px at each end, so the frame shows the data's extent and no other: Tufte,
    *The Visual Display of Quantitative Information* (2nd ed., 2001), pp. 130-132. A chart drawing
    none is not held to it (ADR 0009). The 1px is gestalt's own choice, as for panel alignment.
    """
    problems = []
    for frame in layout.frames(root):
        miss = max(abs(frame.start - frame.data_start), abs(frame.end - frame.data_end))
        if miss > MAX_FRAME_GAP:
            problems.append(
                _problem("range frame", (f"{frame.axis} frame",), _px(miss), MAX_FRAME_GAP, width)
            )
    return list(dict.fromkeys(problems))  # a rule drawn once per row is one frame


def _one_color(spec: dict[str, Any], root: dict[str, Any]) -> list[Problem]:
    """One color per value: each value of a field is drawn in one color across the chart.

    Wherever a chart colors by a field, each value of it is drawn in one color, so a reader who has
    learned a value's color finds it again in every part: Tufte's constancy of design, which "puts
    the emphasis on changes in data, not changes in data frames" (*Envisioning Information*, 1990,
    p. 67; ADR 0013). Context gray and the theme's ink are no color of a value's own, so a value
    drawn in them in one part and in color in another passes; nor does text, which takes its mark's
    hue at text contrast (ADR 0005). ``colors`` lists the colors drawn and ``measured`` how many
    there are. Colors do not change with the width, so they are measured on the first drawing only.
    """
    drawn: dict[tuple[str, str], set[str]] = {}
    for found in layout.value_colors(spec, root):
        if found.color.lower() not in UNCOLORED:
            drawn.setdefault((found.field, found.value), set()).add(found.color)
    return [
        Problem(
            "one color per value", tuple(sorted(colors)), len(colors), 1,
            items=(f"{field} '{value}'",),
        )
        for (field, value), colors in sorted(drawn.items())
        if len(colors) > 1
    ]  # fmt: skip


def _legend_order(root: dict[str, Any]) -> list[Problem]:
    """Legend order: a legend that names the chart's lines lists them in the order they end.

    Lines end top to bottom; the legend is read in reading order, so a horizontal legend runs left
    to right. Huestegge & Philipp, "Effects of spatial compatibility on integration processes in
    graph comprehension" (2011), measured that a legend in the order of the data cuts the time to
    understand a graph and the glances between data and legend. Lines ending at the same height may
    be listed in either order. In a concatenation, a legend is held to the lines of its own view
    only.
    """
    lines = [shape for shape in layout.shapes(root) if shape.kind == "line" and shape.segments]
    problems = []
    for entries in layout.legends(root):
        names = [entry.text for entry in entries]
        view = layout.around(root, entries[0].x, entries[0].y) if entries else None
        own = [
            line
            for line in lines
            if view is None or all(view.contains(*s[:2]) for s in line.segments)
        ]
        heights = layout.end_heights(own, names)
        if heights is None:
            continue  # the legend names something other than the lines
        in_order = sorted(names, key=lambda n: (heights[n], names.index(n)))
        out_of_place = sum(a != b for a, b in zip(names, in_order, strict=True))
        if out_of_place:
            problems.append(Problem("legend order", (), out_of_place, 0, items=tuple(in_order)))
    return problems


def _shared_scales(spec: Any) -> list[Problem]:
    """Shared scales: the Panels of a facet share their x and y scales.

    Panels on shared scales compare by position. Tufte, *Envisioning Information* (1990), ch. 4:
    "Constancy of design puts the emphasis on changes in data, not changes in data frames." A facet
    that resolves a scale as independent breaks it; a concatenation of different charts is not held
    to it.
    """
    found: list[str] = []
    for facet in layout.facets(spec):
        scales = facet.get("resolve", {}).get("scale", {})
        found += [c for c in ("x", "y") if scales.get(c) == "independent" and c not in found]
    return [_problem("shared scales", (channel,), 1, 0, None) for channel in found]


def _shared_ranges(spec: dict[str, Any]) -> list[Problem]:
    """Shared ranges: views of the same chart draw each axis over one range.

    The same chart means the same marks on the same fields. Over one range, the views compare by
    position as a facet's Panels do: Tufte's constancy of design, "Constancy of design puts the
    emphasis on changes in data, not changes in data frames" (*Envisioning Information*, 1990, ch.
    4; ADR 0013). Different charts keep their own, and so do views whose concatenation resolves the
    scale as independent, as a bullet graph's rows do. ``items`` names the channel and the views;
    ``measured`` is how many ranges they draw. A range does not change with the width, so it is
    measured on the first drawing only.
    """
    problems = []
    for group in layout.shared_ranges(spec):
        drawn = {ranged.domain for ranged in group}
        if len(drawn) > 1:
            items = (group[0].channel, *(ranged.view for ranged in group))
            problems.append(_problem("shared ranges", items, len(drawn), 1, None))
    return problems


def _panel_heights(root: dict[str, Any]) -> list[Problem]:
    """Panel height: every Panel's plot is at least 24px tall.

    That is the smallest at which a reader still estimates a line's values well: Heer, Kong &
    Agrawala, "Sizing the horizon" (2009). They measured line charts; holding every Panel to it is
    gestalt's extrapolation.
    """
    heights = [(cell.name, _px(cell.box.height)) for cell in layout.panels(root)]
    return [
        _problem("panel height", (name,), height, MIN_PANEL_HEIGHT, None)
        for name, height in heights
        if height < MIN_PANEL_HEIGHT
    ]


def _readable(color: str) -> Color:
    """``color`` as a color to measure; one that names none, such as an expression, is refused."""
    try:
        return Color(color)
    except ValueError:
        raise GestaltError(
            f"check() measures the contrast of text: it cannot read the color {color!r}; write it "
            "as a CSS color, such as '#1e1e1e'."
        ) from None


def _painted(label: layout.Label, background: Color) -> Color:
    """The color a label shows: its fill, laid over the background as far as it is transparent."""
    fill = _readable(label.fill).set("alpha", label.opacity)
    return Color.layer([fill, background], space="srgb")


def _panel_problems(root: dict[str, Any], width: int | None) -> list[Problem]:
    cells, pieces = layout.panels(root), layout.furniture(root)
    inside = layout.inner_spacing(cells, pieces)
    problems = []
    for first, second, across in layout.neighbours(cells):
        pair = (first.name, second.name)
        if (off := layout.misalignment(first, second, across)) > MAX_MISALIGNMENT:
            problems.append(_problem("panel alignment", pair, _px(off), MAX_MISALIGNMENT, width))
        band = layout.gutter(first, second, across, pieces)
        if inside > 0 and band < MIN_PROXIMITY * inside:
            problems.append(_problem("gutter", pair, round(band / inside, 2), MIN_PROXIMITY, width))
    return problems


def _problem(
    rule: Rule, items: tuple[str, ...], measured: float, threshold: float, width: int | None
) -> Problem:
    """A layout problem: what it involves, measured at one width (or the chart's own size)."""
    return Problem(rule, (), measured, threshold, items=items, width=width)


def _px(value: float) -> float:
    """A distance in px, to a tenth."""
    return float(round(value, 1))


def _categorical(palette: Palette) -> list[Problem]:
    return _contrast(palette) + _separation(palette.colors)


def _sequential(palette: Palette) -> list[Problem]:
    # A ramp's low end sits near the background on purpose, so ramps are held to lightness order
    # instead of contrast; lightness survives every color-vision deficiency (ADR 0001).
    return _lightness_order(palette, middle=0)


def _diverging(palette: Palette) -> list[Problem]:
    colors = palette.colors
    middle = len(colors) // 2  # Palette guarantees an odd number of stops
    return (
        _lightness_order(palette, middle)
        + _arm_balance(colors, middle)
        + _separation((colors[0], colors[-1]))
    )


_RULES: dict[Kind, Callable[[Palette], list[Problem]]] = {
    "categorical": _categorical,
    "sequential": _sequential,
    "diverging": _diverging,
}


def _contrast(palette: Palette) -> list[Problem]:
    background = Color(BACKGROUND_COLORS[palette.background])
    problems = []
    for color in palette.colors:
        ratio = Color(color).contrast(background, method="wcag21")
        if ratio < MIN_CONTRAST:
            problems.append(Problem("contrast", (color,), ratio, MIN_CONTRAST))
    return problems


def _separation(colors: tuple[str, ...]) -> list[Problem]:
    """Every pair of colors must stay apart under each simulated color-vision deficiency."""
    problems = []
    for vision, method in _SIMULATION.items():
        simulated = {c: Color(c).filter(vision, method=method) for c in colors}
        for a, b in combinations(colors, 2):
            delta = simulated[a].delta_e(simulated[b], method="2000")
            if delta < MIN_SEPARATION:
                problems.append(
                    Problem("color-blind separation", (a, b), delta, MIN_SEPARATION, vision)
                )
    return problems


def _lightness_order(palette: Palette, middle: int) -> list[Problem]:
    """Each stop, outward from ``middle``, must be farther in lightness from the background.

    The distance grows strictly from stop to stop, which also makes ``middle`` the stop nearest the
    background.
    """
    background = _lightness(BACKGROUND_COLORS[palette.background])
    distance = [abs(_lightness(c) - background) for c in palette.colors]
    problems = []
    for i in range(1, len(distance)):
        inner, outer = (i, i - 1) if i <= middle else (i - 1, i)
        step = distance[outer] - distance[inner]
        if step <= 0:
            pair = (palette.colors[inner], palette.colors[outer])
            problems.append(Problem("lightness order", pair, step, 0.0))
    return problems


def _arm_balance(colors: tuple[str, ...], middle: int) -> list[Problem]:
    """Mirrored stops of a diverging ramp's two arms must match in lightness."""
    problems = []
    for k in range(1, middle + 1):
        left, right = colors[middle - k], colors[middle + k]
        gap = abs(_lightness(left) - _lightness(right))
        if gap > MAX_ARM_IMBALANCE:
            problems.append(Problem("arm balance", (left, right), gap, MAX_ARM_IMBALANCE))
    return problems


def _lightness(color: str) -> float:
    return float(Color(color).convert("lab")["lightness"])
