"""The ``gestalt`` command line: one Command per Form, reading a table on stdin and writing the
chart's Spec, one line of self-contained Vega-Lite JSON, on stdout (ADR 0012); ``gestalt
check``, which passes a Spec that follows the layout rules through unchanged; ``gestalt
dashboard``, which arranges Specs into a Dashboard (ADR 0013); and ``gestalt render``, which
turns a Spec into SVG, PNG, PDF or HTML.

Each Command's flags are read from its Form's signature, so a new Form gets its Command with no
code here: a parameter becomes a flag of the same name (``small_multiples`` is
``--small-multiples``), ``x`` and ``y`` included; a parameter without a default is a required
flag; a ``bool`` is a switch; a list is a repeated flag. A value of the data, such as
``--highlight 2027``, takes the type of the column it names before the Form sees it: the
series, or else the axis of names or dates, the Forms' one rule for what a value names. stderr
carries the messages the Python API gives. The exit code is 0 when a chart was drawn (a
``FallbackWarning`` or ``BankingWarning`` goes to stderr), 1 when gestalt refused, and 2 when the
Command was misused.
A Command reads nothing but its arguments and stdin, and asks nothing of the network.
"""

import argparse
import collections.abc
import inspect
import io
import json
import re
import sys
import types
import warnings
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, NamedTuple, TextIO, cast, get_args, get_origin

import altair as alt
import pandas as pd
import vl_convert

import gestalt
from gestalt import layout
from gestalt.check import Problem
from gestalt.fields import Value, field_type
from gestalt.form import WIDTHS, named
from gestalt.theme import TopLevel

Form = Callable[..., alt.TopLevelMixin]

REFUSED, MISUSED = 1, 2
"""The exit codes when gestalt refused, and when the Command was misused (argparse's own)."""


def forms() -> dict[str, Form]:
    """Every Form gestalt exports, by name: the functions whose first parameter is ``data``."""
    return {
        name: export
        for name in gestalt.__all__
        if inspect.isfunction(export := getattr(gestalt, name))
        and next(iter(inspect.signature(export).parameters), None) == "data"
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``gestalt`` command with ``argv`` (``sys.argv[1:]`` when ``None``)."""
    arguments = vars(parser().parse_args(argv))
    run: Callable[[dict[str, Any]], int] = arguments.pop("run")
    return run(arguments)


def _draw(arguments: dict[str, Any]) -> int:
    """Run a Form Command: draw its Form from the table it reads, and write the Spec."""
    form: Form = arguments.pop("form")
    dark: bool = arguments.pop("dark")
    command: argparse.ArgumentParser = arguments.pop("command")
    name: str | None = arguments.pop("_file")
    try:
        raw = sys.stdin.buffer.read() if name is None else Path(name).read_bytes()
    except OSError as error:
        command.error(f"cannot read {name}: {error.strerror}")
    active = alt.theme.active
    gestalt.use_theme(dark=dark)
    try:
        data = _read_table(raw, name)
        typed = _typed(form, arguments, data)
        with warnings.catch_warnings(record=True) as warned:
            warnings.simplefilter("always")
            drawn = form(data, **typed).to_dict()
    except ValueError as refusal:
        _write(sys.stderr, str(refusal))
        return REFUSED
    finally:
        alt.theme.enable(active)
    for warning in warned:
        _write(sys.stderr, str(warning.message))
    _write(sys.stdout, json.dumps(drawn, separators=(",", ":")))
    return 0


def _check(arguments: dict[str, Any]) -> int:
    """Run ``gestalt check``: pass the Spec on stdin through unchanged if it follows the layout
    rules at each width, or else write each Problem on stderr and nothing on stdout. The widths
    are the Forms' own (``WIDTHS``) unless given: a Form Command's Spec passes, since its Form
    was checked at them, where ``check()`` alone measures at one width."""
    raw = sys.stdin.buffer.read()
    active = alt.theme.active
    alt.theme.enable("none")  # the Spec carries its own look: measure it as written
    try:
        chart = alt.Chart.from_dict(_spec(raw, _Source("gestalt check reads a Spec on stdin")))
        widths = arguments["widths"] or WIDTHS
        problems = _drawn("check", lambda: gestalt.check(chart, widths))
    except ValueError as refusal:
        _write(sys.stderr, str(refusal))
        return REFUSED
    finally:
        alt.theme.enable(active)
    for problem in problems:
        _write(sys.stderr, _found(problem))
    if problems:
        return REFUSED
    sys.stdout.buffer.write(raw)
    sys.stdout.flush()
    return 0


def _dashboard(arguments: dict[str, Any]) -> int:
    """Run ``gestalt dashboard``: arrange the Specs in the files given, or one on each line of
    stdin, into a Dashboard, most important first, as ``dashboard()`` does, and write its Spec.
    Each Spec is read back as the chart it describes, so ``dashboard()`` refuses what it would
    refuse in Python, with the same message."""
    command: argparse.ArgumentParser = arguments["command"]
    names: list[str] = arguments["files"]
    try:
        files = [(name, Path(name).read_bytes()) for name in names]
    except OSError as error:
        command.error(f"cannot read {error.filename}: {error.strerror}")
    active = alt.theme.active
    alt.theme.enable("none")  # each Spec carries its own look
    try:
        specs = (
            [_spec(raw, _file(name)) for name, raw in files]
            if files
            else _specs_on_stdin(sys.stdin.buffer.read())
        )
        drawn = gestalt.dashboard(*map(_chart, specs), title=arguments["title"]).to_dict()
    except ValueError as refusal:
        _write(sys.stderr, str(refusal))
        return REFUSED
    finally:
        alt.theme.enable(active)
    _write(sys.stdout, json.dumps(drawn, separators=(",", ":")))
    return 0


def _specs_on_stdin(raw: bytes) -> list[dict[str, Any]]:
    """The Specs on the lines of ``raw``, one to a line, as Form Commands write them; blank lines
    are skipped."""
    refusal = "gestalt dashboard reads Specs on stdin"
    lines = [(number, line) for number, line in enumerate(raw.splitlines(), 1) if line.strip()]
    if not lines:
        raise ValueError(f"{refusal}: stdin was empty; pipe a Spec in.")
    return [_spec(line, _Source(refusal, it=f"line {number}")) for number, line in lines]


def _chart(spec: dict[str, Any]) -> TopLevel:
    """The chart ``spec`` describes, read back so it can be a part of another: its data written
    into each view that names it, since a part holds no datasets of its own, and no schema."""
    datasets = spec.get("datasets", {})
    inlined = _inlined(
        {k: v for k, v in spec.items() if k not in ("$schema", "datasets")}, datasets
    )
    return cast(TopLevel, alt.Chart.from_dict(inlined))


def _inlined(node: Any, datasets: dict[str, Any]) -> Any:
    """``node`` with each ``data`` that names one of ``datasets`` holding its values instead."""
    if isinstance(node, list):
        return [_inlined(item, datasets) for item in node]
    if not isinstance(node, dict):
        return node
    data = node.get("data")
    dataset = data.get("name") if isinstance(data, dict) else None
    inlined = {key: _inlined(value, datasets) for key, value in node.items()}
    if dataset in datasets:
        inlined["data"] = {"values": datasets[dataset]}
    return inlined


RENDER_WIDTH = 640
"""The container width, in px, ``gestalt render`` draws a chart that fills its container at:
gestalt's own choice, between the Forms' phone (390px) and desktop (1280px) widths (#108)."""

PNG_SCALE = 2
"""The scale ``gestalt render png`` draws at, so the image stays sharp on a high-density screen,
which has two or more pixels to each CSS pixel: gestalt's own choice (#108)."""

_RENDERERS: dict[str, Callable[[Any], bytes]] = {
    "svg": lambda spec: vl_convert.vegalite_to_svg(spec).encode(),
    "png": lambda spec: vl_convert.vegalite_to_png(spec, scale=PNG_SCALE),
    "pdf": vl_convert.vegalite_to_pdf,
    "html": lambda spec: vl_convert.vegalite_to_html(spec, bundle=True).encode(),
}
"""How ``gestalt render`` writes each format, through vl-convert. The page bundles Vega, so it
loads nothing when it opens."""


def _render(arguments: dict[str, Any]) -> int:
    """Run ``gestalt render``: write the Spec on stdin as a file of the format asked for.

    A chart that fills its container is drawn in one ``--width`` px wide as a page draws it, and
    as ``check`` measures it (``layout.fitted``): whole, axes and legend included, if it is a
    single view or layer or a stack that asks to fit; any other combined chart has each part fill a
    container that wide. Any other chart is drawn at its own size."""
    try:
        spec = _spec(sys.stdin.buffer.read(), _Source("gestalt render reads a Spec on stdin"))
        if layout.fills_container(spec):
            spec = layout.fitted(spec, arguments["width"])
        drawing = _drawn("render", lambda: _RENDERERS[arguments["format"]](spec))
    except ValueError as refusal:
        _write(sys.stderr, str(refusal))
        return REFUSED
    sys.stdout.buffer.write(drawing)
    sys.stdout.flush()
    return 0


def _drawn[T](command: str, draw: Callable[[], T]) -> T:
    """What ``draw`` returns; a Spec vl-convert cannot draw (such as one whose expression does not
    parse) is refused with vl-convert's own reason."""
    try:
        return draw()
    except ValueError as failure:  # vl-convert's errors, a header line then Vega's reason
        lines = [line.strip() for line in str(failure).splitlines() if line.strip()]
        reason = lines[1] if len(lines) > 1 else lines[0] if lines else "no reason given"
        raise ValueError(
            f"gestalt {command} reads a Spec on stdin: vl-convert cannot draw it ({reason}); "
            "fix the Spec."
        ) from None


class _Source(NamedTuple):
    """Where a Command reads a Spec, as its refusals name it: what the Command reads from where
    ("gestalt check reads a Spec on stdin"), why an empty source is refused and what to change,
    what to give it instead, and the Spec itself ("it", or "line 2")."""

    reads: str
    empty: str = "stdin was empty; pipe a Spec in."
    advice: str = "pipe in a Spec, such as a Form Command writes."
    it: str = "it"


def _file(name: str) -> _Source:
    """A Spec read from the file ``name``."""
    return _Source(
        f"gestalt dashboard reads a Spec from {name}",
        "the file is empty; write a Spec to it.",
        "write a Spec to it, such as a Form Command writes.",
    )


def _spec(raw: bytes, source: _Source) -> dict[str, Any]:
    """The Spec ``raw`` holds, read from ``source``."""
    reads, advice, it = source.reads, source.advice, source.it
    if not raw.strip():
        raise ValueError(f"{reads}: {source.empty}")
    try:
        spec: dict[str, Any] = json.loads(raw.decode("utf-8-sig"))  # a chart's schema: an object
    except ValueError:  # UnicodeDecodeError included
        raise ValueError(f"{reads}: {it} is not JSON; {advice}") from None
    try:
        alt.Chart.from_dict(spec)  # any top-level chart: layer, facet…
    except Exception:  # Altair's schema errors share no narrower class
        raise ValueError(
            f"{reads}: {it} is not a whole Vega-Lite chart, its data included; {advice}"
        ) from None
    if _loads(spec):
        raise ValueError(f"{reads}: {it} loads from a URL; {advice}")
    return spec


_INLINE = {"values", "datasets"}
"""Where a Spec holds its data, whose values (a column named ``url`` among them) load nothing."""


def _loads(spec: Any) -> bool:
    """Whether ``spec`` names a URL to load, anywhere outside its data: data, an image, a lookup
    or a map, the ways a Spec asks the network for something, which a Command never does."""
    if isinstance(spec, list):
        return any(map(_loads, spec))
    if not isinstance(spec, dict):
        return False
    return "url" in spec or any(_loads(v) for key, v in spec.items() if key not in _INLINE)


def _found(problem: Problem) -> str:
    """``problem`` on one line, named as the Forms' refusals name it, with the width it was
    measured at and the measured value against the threshold. A label's own line breaks become
    spaces, so each Problem keeps to one line."""
    at = "" if problem.width is None else f" at {problem.width}px"
    found = (
        f"gestalt check found {named(problem)}{at}: measured {problem.measured:g}, threshold "
        f"{problem.threshold:g}; change what it names."
    )
    return " ".join(found.splitlines())


def _typed(form: Form, arguments: dict[str, Any], data: pd.DataFrame) -> dict[str, Any]:
    """``arguments`` with each value given for a parameter that takes the data's values (such as
    ``highlight``) in the type of the column it names, so ``--highlight 2027`` is the number
    2027. A value that cannot take that type stays as written; either way the Form's own
    refusal applies to a value that matches nothing."""
    column = _named_column(arguments, data)
    typed = dict(arguments)
    for parameter in inspect.signature(form).parameters.values():
        given = arguments.get(parameter.name)
        if _takes_values(parameter.annotation) and isinstance(given, list) and column is not None:
            typed[parameter.name] = [_as(value, column) for value in given]
    return typed


def _named_column(arguments: dict[str, Any], data: pd.DataFrame) -> pd.Series | None:
    """The column a value of the data names, by the Forms' one rule: the series, or else the axis
    of names or dates, ``y`` then ``x``. ``None`` when there is none, as for a Form that refuses
    ``highlight`` without a series."""
    if arguments.get("series") in data.columns:
        series: pd.Series = data[arguments["series"]]
        return series
    axes: list[pd.Series] = [data[arguments[a]] for a in "yx" if arguments.get(a) in data.columns]
    return next((axis for axis in axes if field_type(axis) != "quantitative"), None)


def _takes_values(annotation: Any) -> bool:
    """Whether ``annotation`` takes the data's values (a ``Value``, alone or in a list) rather
    than a column's name."""
    parts = set(get_args(annotation))
    lists = {get_args(part)[0] for part in parts if get_origin(part) is collections.abc.Sequence}
    return set(get_args(Value)) <= parts | {p for v in lists for p in get_args(v)}


def _as(value: str, column: pd.Series) -> Any:
    """``value`` in the type of ``column``'s values, or as written if it cannot take it."""
    if isinstance(column.dtype, pd.CategoricalDtype):
        return _as(value, pd.Series(column.cat.categories))
    try:
        if pd.api.types.is_bool_dtype(column):
            return {"true": True, "false": False}.get(value.lower(), value)
        if pd.api.types.is_integer_dtype(column):
            number = float(value)
            return int(number) if number.is_integer() else number
        if pd.api.types.is_float_dtype(column):
            return float(value)
        if pd.api.types.is_datetime64_any_dtype(column):
            moment = pd.Timestamp(value)
            zone = getattr(column.dt, "tz", None)  # a date alone falls in the column's zone
            return moment if zone is None or moment.tzinfo else moment.tz_localize(zone)
    except ValueError:
        pass
    return value


_EXTENSIONS = {
    ".csv": "CSV",
    ".json": "JSON",
    ".jsonl": "JSON",
    ".ndjson": "JSON",
    ".parquet": "Parquet",
    ".pq": "Parquet",
}
"""The formats a Command reads, by a file's extension."""

_INSTALL_PARQUET = 'pip install "gestalt[parquet] @ git+https://github.com/apmalong/gestalt"'
"""The command that installs gestalt with pyarrow, which reads Parquet, in quotes that every
shell reads alike."""


def _read_table(raw: bytes, name: str | None) -> pd.DataFrame:
    """The table in ``raw``, read from the file ``name`` or, when ``None``, from stdin: CSV, JSON
    or Parquet, told by the file's extension or else by the content; text read as UTF-8 whatever
    the platform's code page; ISO 8601 dates read as dates. A table that cannot be read is
    refused."""
    kind = _EXTENSIONS.get(Path(name).suffix.lower(), "") if name else ""
    kind = kind or _sniffed(raw)
    where = "on stdin" if name is None else f"from {name}"
    refusal = f"gestalt reads a {kind} table {where}"
    if not raw.strip():
        raise ValueError(
            f"{refusal}: stdin was empty; pipe a table in."
            if name is None
            else f"{refusal}: the file is empty; write a table to it."
        )
    return _with_dates(_READERS[kind](raw, refusal))


def _sniffed(raw: bytes) -> str:
    """The format of ``raw`` by its content: Parquet's magic bytes, JSON's leading ``[`` or
    ``{``, else CSV."""
    if raw.startswith(b"PAR1"):
        return "Parquet"
    return "JSON" if raw.lstrip(b"\xef\xbb\xbf \t\r\n")[:1] in (b"[", b"{") else "CSV"


def _text(raw: bytes, refusal: str) -> str:
    """``raw`` read as UTF-8, with or without a byte order mark."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(
            f"{refusal} in UTF-8: it holds bytes that are not UTF-8; save the table as UTF-8."
        ) from None


def _read_csv(raw: bytes, refusal: str) -> pd.DataFrame:
    """The CSV table ``raw``; a row with more fields than the header is refused."""
    text = _text(raw, refusal)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", pd.errors.ParserWarning)
            return pd.read_csv(io.StringIO(text), index_col=False)
    except (pd.errors.ParserError, pd.errors.ParserWarning):
        raise ValueError(
            f"{refusal}: a row holds more fields than the header names; fix the table."
        ) from None


def _read_json(raw: bytes, refusal: str) -> pd.DataFrame:
    """The JSON table ``raw``: an array of records, or one record per line, each value a string,
    number, bool or null, read as the type JSON gives it (``"02134"`` stays text)."""
    text = _text(raw, refusal)
    lines = text.lstrip()[:1] == "{"
    try:
        table = pd.read_json(io.StringIO(text), lines=lines, dtype=False, convert_dates=False)
        records = all(isinstance(name, str) for name in table.columns)  # scalars get number names
    except ValueError:
        records = False
    if not records:
        raise ValueError(
            f"{refusal}: it is neither an array of records nor one record per line; fix the table."
        )
    if table.empty:
        raise ValueError(f"{refusal}: it holds no records; give it at least one.")
    for name in table.columns:
        if table[name].map(lambda value: isinstance(value, dict | list)).any():
            raise ValueError(
                f"{refusal}: a value in {name!r} is an object or a list; flatten the records to "
                "one value per field."
            )
    return table


def _read_parquet(raw: bytes, refusal: str) -> pd.DataFrame:
    """The Parquet table ``raw``, read with pyarrow, the ``parquet`` extra: its dates as pandas
    dates and its decimals as floats, since pandas would hold either as Python objects, which a
    Form cannot draw."""
    try:
        table = pd.read_parquet(
            io.BytesIO(raw), engine="pyarrow", to_pandas_kwargs={"date_as_object": False}
        )
    except ImportError:
        raise ValueError(
            f"{refusal}: pyarrow is not installed; install the extra: {_INSTALL_PARQUET}"
        ) from None
    except (ValueError, OSError):
        raise ValueError(
            f"{refusal}: it is not a Parquet file pyarrow can read; fix the file."
        ) from None
    decimals = [
        name for name in table.columns if pd.api.types.infer_dtype(table[name]) == "decimal"
    ]
    return table.astype(dict.fromkeys(decimals, float))


_READERS = {"CSV": _read_csv, "JSON": _read_json, "Parquet": _read_parquet}
"""How each format a Command reads is read."""


def _with_dates(table: pd.DataFrame) -> pd.DataFrame:
    """``table`` with each column of text whose every value is an ISO 8601 date or time read as
    dates, since a CSV carries no types. Only ISO 8601 is read, so ``01/02/2026`` (January or
    February) is never guessed."""
    dates = {}
    for name in table.columns:
        column = table[name]
        if pd.api.types.is_string_dtype(column) and column.notna().any():
            try:
                dates[name] = pd.to_datetime(column, format="ISO8601")
            except (ValueError, TypeError):
                continue
    return table.assign(**dates)


def _write(stream: TextIO, line: str) -> None:
    """Write ``line`` to ``stream`` as UTF-8, ended by ``\\n``, whatever the platform's code page
    and line ending."""
    stream.buffer.write(f"{line}\n".encode())
    stream.flush()


def parser() -> argparse.ArgumentParser:
    """The ``gestalt`` parser: a sub-command per Form."""
    parser = argparse.ArgumentParser(
        prog="gestalt",
        description="Draw a chart that follows the research as a Spec, check it, and render it.",
    )
    commands = parser.add_subparsers(title="commands", required=True, metavar="COMMAND")
    for name, form in forms().items():
        summary = (inspect.getdoc(form) or "").split("\n\n")[0].replace("\n", " ")
        summary = re.sub(r"``|\*(?=\S)|(?<=\S)\*", "", summary)  # reST marks, read as plain text
        command = commands.add_parser(
            name,
            help=summary,
            description=f"{summary} Reads a table, CSV, JSON or Parquet, from FILE or stdin.",
        )
        command.set_defaults(run=_draw, form=form, command=command)
        for parameter in list(inspect.signature(form).parameters.values())[1:]:
            _add_flag(command, parameter)
        command.add_argument("--dark", action="store_true", help="draw for a dark background")
        command.add_argument(  # a name no Form parameter takes, so the two never clash
            "_file",
            nargs="?",
            metavar="FILE",
            help="the table: CSV, JSON or Parquet; stdin if none",
        )
    check = commands.add_parser(
        "check",
        help="Pass a Spec through if it follows gestalt's layout rules.",
        description=(
            "Read a Spec on stdin and write it to stdout unchanged if it follows gestalt's layout "
            "rules; otherwise write each Problem on stderr, nothing on stdout, and exit 1. A Spec "
            "that fills its container is measured at each width; any other at its own size."
        ),
    )
    check.set_defaults(run=_check)
    check.add_argument(
        "--width",
        dest="widths",
        type=_pixels,
        action="append",
        help=f"a container width in px; repeat for each; {' and '.join(map(str, WIDTHS))} if none",
    )
    dashboard = commands.add_parser(
        "dashboard",
        help="Arrange Specs into one Dashboard, most important first.",
        description=(
            "Arrange the Specs in FILE..., or one on each line of stdin, into one Dashboard, one "
            "part to a row in the order given, most important first, and write its Spec. A "
            "Dashboard's Spec given as a part is a Section. Refuses what dashboard() refuses."
        ),
    )
    dashboard.set_defaults(run=_dashboard, command=dashboard)
    dashboard.add_argument("--title", help="the title of the whole")
    dashboard.add_argument(
        "files",
        nargs="*",
        metavar="FILE",
        help="a Spec, such as a Form Command writes; stdin if none",
    )
    render = commands.add_parser(
        "render",
        help="Turn a Spec into an SVG, PNG, PDF or HTML file.",
        description=(
            f"Read a Spec on stdin and write it to stdout as SVG, PNG (at {PNG_SCALE}x the size), "
            "PDF or a self-contained HTML page. On one machine the same Spec gives the same bytes, "
            "except PDF, whose bytes differ though it draws the same; text is drawn in the "
            "machine's own fonts."
        ),
    )
    render.set_defaults(run=_render)
    render.add_argument("format", choices=list(_RENDERERS), help="the file to write")
    render.add_argument(
        "--width",
        type=_pixels,
        default=RENDER_WIDTH,
        help=f"the container width in px, for a Spec that fills it; {RENDER_WIDTH} if none",
    )
    return parser


def _pixels(text: str) -> int:
    """``text`` as a width: a whole number of pixels above 0."""
    if not text.isdigit() or int(text) == 0:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number of pixels above 0")
    return int(text)


def _add_flag(command: argparse.ArgumentParser, parameter: inspect.Parameter) -> None:
    """The flag of one of a Form's parameters."""
    flag = "--" + parameter.name.replace("_", "-")
    if parameter.annotation is bool:
        command.add_argument(flag, dest=parameter.name, action="store_true")
        return
    required = parameter.default is inspect.Parameter.empty
    settings: dict[str, Any] = {
        "dest": parameter.name,
        "required": required,
        "default": None if required else parameter.default,
    }
    if _is_list(parameter.annotation):
        settings |= {"action": "append", "help": "repeat for each value"}
    command.add_argument(flag, **settings)


def _is_list(annotation: Any) -> bool:
    """Whether ``annotation`` takes a list of values: a ``Sequence[...]``, alone or in a union."""
    parts = get_args(annotation) if isinstance(annotation, types.UnionType) else (annotation,)
    return any(get_origin(part) is collections.abc.Sequence for part in parts)
