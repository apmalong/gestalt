"""The ``gestalt`` command line: one Command per Form, reading a table on stdin and writing the
chart's Spec, one line of self-contained Vega-Lite JSON, on stdout (ADR 0012).

Each Command's flags are read from its Form's signature, so a new Form gets its Command with no
code here: a parameter becomes a flag of the same name (``small_multiples`` is
``--small-multiples``), ``x`` and ``y`` included; a parameter without a default is a required
flag; a ``bool`` is a switch; a list is a repeated flag. A value of the data, such as
``--highlight 2027``, takes the type of the column it names before the Form sees it: the
series, or else the axis of names or dates, the Forms' one rule for what a value names. stderr
carries the messages the Python API gives. The exit code is 0 when a chart was drawn (a
``FallbackWarning`` goes to stderr), 1 when gestalt refused, and 2 when the Command was misused.
A Command reads nothing but its arguments and stdin, and asks nothing of the network.
"""

import argparse
import collections.abc
import inspect
import io
import json
import sys
import types
import warnings
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, TextIO, get_args, get_origin

import altair as alt
import pandas as pd

import gestalt
from gestalt.fields import Value, field_type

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
    arguments = vars(_parser().parse_args(argv))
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
    """The Parquet table ``raw``, read with pyarrow, the ``parquet`` extra."""
    try:
        return pd.read_parquet(io.BytesIO(raw))
    except ImportError:
        raise ValueError(
            f"{refusal}: pyarrow is not installed; install the extra: {_INSTALL_PARQUET}"
        ) from None
    except (ValueError, OSError):
        raise ValueError(
            f"{refusal}: it is not a Parquet file pyarrow can read; fix the file."
        ) from None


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


def _parser() -> argparse.ArgumentParser:
    """The ``gestalt`` parser: a sub-command per Form."""
    parser = argparse.ArgumentParser(
        prog="gestalt", description="Draw a chart that follows the research, as a Spec."
    )
    commands = parser.add_subparsers(title="commands", required=True, metavar="COMMAND")
    for name, form in forms().items():
        summary = (inspect.getdoc(form) or "").split("\n\n")[0].replace("\n", " ")
        summary = summary.replace("``", "")
        command = commands.add_parser(
            name,
            help=summary,
            description=f"{summary} Reads a table, CSV, JSON or Parquet, from FILE or stdin.",
        )
        command.set_defaults(form=form, command=command)
        for parameter in list(inspect.signature(form).parameters.values())[1:]:
            _add_flag(command, parameter)
        command.add_argument("--dark", action="store_true", help="draw for a dark background")
        command.add_argument(  # a name no Form parameter takes, so the two never clash
            "_file",
            nargs="?",
            metavar="FILE",
            help="the table: CSV, JSON or Parquet; stdin if none",
        )
    return parser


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
