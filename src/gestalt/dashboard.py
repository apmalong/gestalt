"""Dashboards: Forms that gestalt arranges into one Spec, in the order of importance their maker
gives (ADR 0013)."""

import itertools
import json
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any, cast

import altair as alt

from gestalt import layout
from gestalt.form import FORM_TAG, form_of, plain, verified
from gestalt.label import readable
from gestalt.palettes import BACKGROUND_COLORS, categorical
from gestalt.theme import SPACING, UNCOLORED, TopLevel

TITLE_SIZE = 21
"""The Dashboard's title size in px: a size of the classic typographic scale (Bringhurst, *The
Elements of Typographic Style*, section 3.1.1), well above the 13px Vega-Lite gives a Form's title,
so it reads as heading the whole. Which step is gestalt's own (ADR 0013)."""

SECTION_TITLE_SIZE = 18
"""A Section's title size in px: the step below ``TITLE_SIZE`` on the classic typographic scale
(Bringhurst, *The Elements of Typographic Style*, section 3.1.1), still above a Form's 13px, so
titles step down from the whole to its Sections to their parts. Which step is gestalt's own (ADR
0013)."""


PART_GAP = SPACING[3]
"""Space between two parts, in px: a step above the 16px between the rows of a stacked Form, such
as a bullet graph's, so each part reads as one Group: a step up the Spacing scale clears the 1.5
times that makes people group by proximity (Kubovy, Holcombe & Wagemans, "On the lawfulness of
grouping by proximity", 1998, via Wagemans et al., "A century of Gestalt psychology in visual
perception", 2012). The value is gestalt's own (ADR 0004, ADR 0013)."""

SECTION_GAP = SPACING[4]
"""Space between two rows of a Dashboard that holds Sections, in px: a step above ``PART_GAP``,
the space between the parts inside a Section, so each Section reads as one Group, by the same
proximity ratio (Kubovy, Holcombe & Wagemans, 1998, via Wagemans et al., 2012). The value is
gestalt's own (ADR 0004, ADR 0013)."""


def dashboard(*parts: TopLevel, title: str | None = None) -> alt.VConcatChart:
    """Several Forms shown together as one chart, most important first.

    gestalt juxtaposes the parts, Munzner's juxtapose (*Visualization Analysis and Design*, 2014,
    ch. 12), one to a row in the order given, so the first is read first, at the top left, as Few
    places what matters most (*Information Dashboard Design*, 2006). The parts' theme moves to the
    top, so the whole looks as each part did; parts drawn for one background share it, so the
    whole takes the first part's. A Dashboard given as a part is a Section: it takes a row of its
    own, its title a step smaller, set further apart from its neighbours than its parts are from
    each other. Sections nest one level deep. The Dashboard passes ``check()`` at the widths every
    Form is checked at (ADR 0006).
    """
    if not parts:
        raise ValueError("dashboard() arranges Forms: it was given none; pass at least one Form.")
    sections = [_sections(part) for part in parts]
    for number, (part, held) in enumerate(zip(parts, sections, strict=True), start=1):
        if form_of(part) is None and held is None:
            raise ValueError(
                f"dashboard() arranges Forms: part {number} is not a chart a Form or dashboard() "
                "drew; draw it with a Form."
            )
        if held:
            raise ValueError(
                f"dashboard() nests Sections one level deep: part {number} holds a Section of its "
                "own; pass that Section's parts here instead."
            )
    backgrounds = [_background(part) for part in parts]
    for number, background in enumerate(backgrounds[1:], start=2):
        if background != backgrounds[0]:
            raise ValueError(
                f"dashboard() draws for one background: part 1 was drawn for {backgrounds[0]} and "
                f"part {number} for {background}; draw every part after the same use_theme()."
            )
    config = parts[0].config
    rows = [
        _bare(part) if held is None else _section(part)
        for part, held in zip(parts, sections, strict=True)
    ]
    count = sum(held is not None for held in sections)
    chart: alt.VConcatChart = alt.vconcat(
        *rows, spacing=SECTION_GAP if count else PART_GAP, autosize=dict(layout.FIT)
    ).resolve_scale(color="independent")
    chart.config = config
    chart.usermeta = {FORM_TAG: {"sections": count}}
    if title is not None:
        chart = chart.properties(title=alt.Title(title, fontSize=TITLE_SIZE))
    _unique_names(chart)
    _one_color_per_value(chart)
    _one_range_per_chart(chart)
    drawn = chart.vconcat
    inner = [row for row, held in zip(drawn, sections, strict=True) if held is not None]
    titled = [chart, *drawn, *(part for row in inner for part in row.vconcat)]
    _on_left_edge(chart, cast(list[TopLevel], titled))
    return verified(chart, "dashboard() draws only dashboards that pass check()")


def _unique_names(chart: alt.VConcatChart) -> None:
    """Give each named mark in ``chart`` a name of its own: a second ``gestalt_range_frame_x``
    becomes ``gestalt_range_frame_x_2``, or the next number no mark has, since the panels of
    small multiples already number theirs. Vega-Lite draws marks of one name as one, so a range
    frame named as another part's is drawn without its ends (``layout.frame_name``)."""
    named = [
        (drawing, name)
        for drawing in _all_drawings(chart)
        if isinstance(name := getattr(drawing, "name", alt.Undefined), str)
    ]
    taken = {name for _, name in named}
    kept: set[str] = set()
    for drawing, name in named:
        if name not in kept:
            kept.add(name)
            continue
        drawing.name = next(f"{name}_{n}" for n in itertools.count(2) if f"{name}_{n}" not in taken)
        taken.add(drawing.name)


def _one_range_per_chart(chart: alt.VConcatChart) -> None:
    """Draw the parts of the same chart, the same marks on the same fields, over one range on
    each axis, dates included, the smallest that holds every one of theirs, so they compare by
    position as a facet's Panels do: Tufte's constancy of design (*Envisioning Information*, 1990,
    ch. 4; ADR 0013). Parts of different Forms keep their own ranges, and so does each row of a
    bullet graph."""
    views = dict(_views(chart, ""))
    for group in layout.shared_ranges(layout.fitted(chart.to_dict(), layout.DEFAULT_WIDTH)):
        domain = [min(r.domain[0] for r in group), max(r.domain[1] for r in group)]
        for ranged in group:
            for drawn in _drawings(views[ranged.prefix]):
                _set_domain(drawn, ranged.channel, domain)


def _all_drawings(chart: Any) -> Iterator[Any]:
    """Every view of ``chart`` and every layer or faceted chart inside each."""
    for _, view in _views(chart, ""):
        yield from _drawings(view)


def _views(node: Any, prefix: str) -> Iterator[tuple[str, Any]]:
    """Each view of ``node`` that is not a concatenation, by its place in Vega-Lite's names
    (``concat_1_concat_0_``), as ``layout.shared_ranges`` names it."""
    for key in ("vconcat", "hconcat", "concat"):
        children = getattr(node, key, alt.Undefined)
        if isinstance(children, list):
            for i, child in enumerate(children):
                yield from _views(child, f"{prefix}concat_{i}_")
            return
    yield prefix, node


def _drawings(node: Any) -> Iterator[Any]:
    """``node`` and each layer or faceted chart inside it: everything that may encode x or y."""
    yield node
    for child in getattr(node, "layer", None) or []:
        yield from _drawings(child)
    spec = getattr(node, "spec", alt.Undefined)
    if isinstance(spec, alt.SchemaBase):
        yield from _drawings(spec)


def _names_a_field(channel: alt.SchemaBase) -> bool:
    """Whether ``channel`` encodes a field, given as one or in Altair's shorthand. It is read from
    what the channel holds: Altair cannot write every channel apart from its chart, whose data
    gives a field its type (#171)."""
    if channel._kwds.get("field", alt.Undefined) is not alt.Undefined:
        return True
    shorthand = channel._kwds.get("shorthand")
    return isinstance(shorthand, str) and "field" in alt.utils.parse_shorthand(shorthand)


def _set_domain(drawing: Any, channel: str, domain: list[float]) -> None:
    """Give the scale of ``drawing``'s ``channel`` the domain ``domain``, if it encodes a field:
    a fixed value, such as a frame's place at the plot's edge or a rule at zero, has none of its
    own."""
    encoding = getattr(drawing, "encoding", alt.Undefined)
    encoded = (
        getattr(encoding, channel, alt.Undefined) if isinstance(encoding, alt.SchemaBase) else None
    )
    if not isinstance(encoded, alt.SchemaBase) or not _names_a_field(encoded):
        return
    # Item access: on a channel, the attribute ``scale`` is Altair's method for setting it. A
    # channel object Altair built from a Spec holds no key it was not given.
    try:
        scale = encoded["scale"]
    except KeyError:
        scale = alt.Undefined
    if scale is alt.Undefined:
        encoded["scale"] = alt.Scale(domain=domain)
    elif isinstance(scale, alt.SchemaBase | dict):
        scale["domain"] = domain


def _bare[C: TopLevel](part: C) -> C:
    """A copy of ``part`` without its theme config, the tag naming its Form and its fit to the
    container, which a concatenation holds only at its top."""
    copy = cast(C, part.copy())
    copy.config = alt.Undefined
    copy.usermeta = alt.Undefined
    copy.autosize = alt.Undefined
    return copy


def _section(part: TopLevel) -> TopLevel:
    """A Dashboard made a Section: bare, as any part, with its title a step smaller, whether
    ``dashboard()`` set it or Altair did, and the rest of the title kept."""
    section = _bare(part)
    section.title = _retitled(part.title, fontSize=SECTION_TITLE_SIZE)
    return section


def _one_color_per_value(chart: alt.VConcatChart) -> None:
    """Draw each value of a field in one color across ``chart``'s parts: the first part to color
    a value fixes its color, and later parts follow, their Highlight included; a value new to a
    later part keeps its own color if no other value has it yet, else takes the next color of
    the palette no value has. Context gray and ink stay as they are, and labels take their
    value's color at text contrast (ADR 0005). Tufte's constancy of design (*Envisioning
    Information*, 1990, p. 67; ADR 0013).

    Each part keeps a color scale of its own (``resolve``), so what its spec names is what is
    drawn: Vega-Lite would otherwise share one scale across the parts and draw the first part's
    colors for every value they share, whatever the later parts name.
    """
    background = layout.background(chart.to_dict())
    palette = _Palette(background)
    scales = list(_color_scales(chart))
    fixed: dict[tuple[str, str], str] = {}
    for scale in (scale for scale in scales if not scale.text):
        _fix_colors(scale, fixed, palette)
        scale.recolor(lambda key, color: color if color.lower() in UNCOLORED else fixed[key])
    text_shades = {readable(color, background).lower() for color in palette.colors}
    for scale in (scale for scale in scales if scale.text):
        scale.recolor(
            lambda key, color: (
                readable(fixed[key], background)
                if color.lower() in text_shades and key in fixed
                else color
            )
        )


def _fix_colors(
    scale: "_ColorScale", fixed: dict[tuple[str, str], str], palette: "_Palette"
) -> None:
    """Fix the color of each value ``scale`` is the first to color, in ``fixed``, and refuse
    values it tells apart that an earlier part drew in one color.

    A new value keeps the color its part gave it unless an earlier part gave that color to
    another value; then it takes the palette's first color no value has (gestalt's own choice:
    the palette's order is the order of its colors' separation). Values the part draws in one
    color, a Highlight's, take one color together, as the Focus has one strong color (Few,
    *Now You See It*, 2009)."""
    earlier = {color for (field, _), color in fixed.items() if field == scale.field}
    colored = [(value, color) for value, color in scale.colors() if color.lower() not in UNCOLORED]
    new = [
        (value, color) for value, color in colored if (scale.field, json.dumps(value)) not in fixed
    ]
    taken = earlier | {color for _, color in new}
    moved: dict[str, str] = {}
    for value, color in new:
        if color in earlier and color not in moved:
            moved[color] = palette.first_free(taken, scale.field)
            taken.add(moved[color])
        fixed[(scale.field, json.dumps(value))] = moved.get(color, color)
    drawn: dict[str, tuple[Any, str]] = {}
    for value, color in colored:
        first, color_first = drawn.setdefault(
            fixed[(scale.field, json.dumps(value))], (value, color)
        )
        if color_first != color:
            raise ValueError(
                f"dashboard() gives each value one color: {scale.field!r} values {first!r} and "
                f"{value!r} share a color in one part and are told apart in a later one; put "
                "the part that tells them apart first."
            )


@dataclass
class _Palette:
    """The categorical palette for the Dashboard's background."""

    background: str

    @property
    def dark(self) -> bool:
        return self.background == BACKGROUND_COLORS["dark"]

    @property
    def colors(self) -> Sequence[str]:
        return categorical(self.dark).colors

    def first_free(self, taken: set[str], field: str) -> str:
        """Its first color not in ``taken``; refuses a field that has used every color."""
        free = [color for color in self.colors if color not in taken]
        if not free:
            raise ValueError(
                f"dashboard() gives each value one color: {field!r} has more colored values "
                f"across its parts than the {len(self.colors)} colors of the "
                f"{'dark' if self.dark else 'light'} palette; color fewer values."
            )
        return free[0]


@dataclass
class _ColorScale:
    """A view's color encoding that names a color for each value of ``field``, and whether the
    view draws text."""

    view: Any
    encoding: dict[str, Any]
    field: str
    text: bool

    def colors(self) -> list[tuple[Any, str]]:
        """Each value with the color named for it."""
        scale = self.encoding["scale"]
        return list(zip(scale["domain"], scale["range"], strict=True))

    def recolor(self, color_of: Callable[[tuple[str, str], str], str]) -> None:
        """Name a new color for each value: ``color_of((field, value as JSON), color)``."""
        self.encoding["scale"]["range"] = [
            color_of((self.field, json.dumps(v)), c) for v, c in self.colors()
        ]
        self.view.encoding.color = alt.Color.from_dict(self.encoding)


def _color_scales(chart: Any) -> Iterator[_ColorScale]:
    """Each color encoding in ``chart`` that names a color for each value of a field, in reading
    order: layers and stacked views in turn."""
    for key in ("layer", "vconcat", "hconcat", "concat"):
        views = getattr(chart, key, alt.Undefined)
        if isinstance(views, list):
            for view in views:
                yield from _color_scales(view)
    encoding = getattr(chart, "encoding", alt.Undefined)
    spec = plain(getattr(encoding, "color", None))
    if not isinstance(spec, dict):
        return
    scale = spec.get("scale")
    if "field" not in spec or not isinstance(scale, dict):
        return
    domain, colors = scale.get("domain"), scale.get("range")
    if not isinstance(domain, list) or not isinstance(colors, list) or len(domain) != len(colors):
        return
    mark = plain(chart.mark)
    kind = mark.get("type") if isinstance(mark, dict) else mark
    yield _ColorScale(chart, spec, str(spec["field"]), kind == "text")


def _on_left_edge(chart: alt.VConcatChart, titled: Iterable[TopLevel]) -> None:
    """Start the title of each of ``titled``, all in ``chart``, on the chart's left edge: the
    furthest left anything in it is drawn, such as a y axis title or a long row name.

    Vega starts a title where its own chart's drawing starts, which moves with its labels, so
    titles one above another would start at different places. Anchored instead to the plot
    areas, which a stack lines up, and shifted by one distance, they share a single edge in any
    renderer, and the headings read down one line: "the axes and other graphical elements of the
    individual panels should all be aligned to each other" (Wilke, *Fundamentals of Data
    Visualization*, 2019, section 21.2). Which edge is gestalt's own (#147). The distance is
    measured once, without the titles themselves: labels keep their size at every container
    width. A title placed elsewhere with Altair's ``anchor`` starts on the edge too.
    """
    root = layout.scene(layout.fitted(chart.to_dict(), layout.DEFAULT_WIDTH))
    plots = [panel.box for panel in layout.panels(root)]
    drawn = [piece.box for piece in layout.furniture(root) if piece.role != "title-text"]
    dx = round(min(box.x1 for box in drawn + plots) - min(box.x1 for box in plots))
    for part in titled:
        part.title = _retitled(part.title, anchor="start", frame="group", dx=dx)


def _retitled(title: Any, **settings: Any) -> Any:
    """``title``, given as text or as an ``alt.Title``, with ``settings`` added and the rest
    kept; a chart with no title keeps none."""
    if isinstance(title, alt.SchemaBase) and not isinstance(title, alt.Title):
        title = plain(title)  # a title read back from a Spec
    if isinstance(title, dict):
        title = alt.Title.from_dict(title)
    if isinstance(title, str):
        return alt.Title(title, **settings)
    if isinstance(title, alt.Title):
        changed = title.copy()
        for name, value in settings.items():
            setattr(changed, name, value)
        return changed
    return title


def _sections(part: TopLevel) -> int | None:
    """How many Sections ``part`` holds, from the tag ``dashboard()`` gives it, or ``None`` for a
    chart that is not a Dashboard."""
    usermeta = plain(part.usermeta)
    tag = usermeta.get(FORM_TAG) if isinstance(usermeta, dict) else None
    sections = tag.get("sections") if isinstance(tag, dict) else None
    return sections if isinstance(sections, int) else None


def _background(part: TopLevel) -> str:
    """The background ``part`` was drawn for: light or dark, as its Form's theme names it, or the
    color itself when it was changed with Altair."""
    color = layout.background(part.to_dict())
    return next((name for name, value in BACKGROUND_COLORS.items() if value == color), color)
