"""The ``gestalt`` command line: one Command per Form, reading a table on stdin and writing the
chart's Spec, one line of self-contained Vega-Lite JSON, on stdout (ADR 0012).

Each Command's flags are read from its Form's signature, so a new Form gets its Command with no
code here: a parameter becomes a flag of the same name (``small_multiples`` is
``--small-multiples``), ``x`` and ``y`` included; a parameter without a default is a required
flag; a ``bool`` is a switch; a list is a repeated flag. stderr carries the messages the Python
API gives. The exit code is 0 when a chart was drawn (a ``FallbackWarning`` goes to stderr), 1
when gestalt refused, and 2 when the Command was misused. A Command reads nothing but its
arguments and stdin, and asks nothing of the network.
"""

import argparse
import collections.abc
import inspect
import json
import sys
import types
import warnings
from collections.abc import Callable, Sequence
from typing import Any, TextIO, get_args, get_origin

import altair as alt
import pandas as pd

import gestalt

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
    try:
        data = _with_dates(pd.read_csv(sys.stdin.buffer))  # UTF-8, whatever the code page
    except (pd.errors.EmptyDataError, pd.errors.ParserError) as error:
        _write(sys.stderr, f"gestalt reads a CSV table on stdin: {error}")
        return REFUSED
    gestalt.use_theme(dark=dark)
    try:
        with warnings.catch_warnings(record=True) as warned:
            warnings.simplefilter("always")
            drawn = form(data, **arguments).to_dict()
    except ValueError as refusal:
        _write(sys.stderr, str(refusal))
        return REFUSED
    finally:
        gestalt.use_theme()
    for warning in warned:
        _write(sys.stderr, str(warning.message))
    _write(sys.stdout, json.dumps(drawn, separators=(",", ":")))
    return 0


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
        command = commands.add_parser(
            name, help=summary, description=f"{summary} Reads a CSV table on stdin."
        )
        command.set_defaults(form=form)
        for parameter in list(inspect.signature(form).parameters.values())[1:]:
            _add_flag(command, parameter)
        command.add_argument("--dark", action="store_true", help="draw for a dark background")
    return parser


def _add_flag(command: argparse.ArgumentParser, parameter: inspect.Parameter) -> None:
    """The flag of one of a Form's parameters."""
    flag = "--" + parameter.name.replace("_", "-")
    required = parameter.default is inspect.Parameter.empty
    if parameter.annotation is bool:
        command.add_argument(flag, dest=parameter.name, action="store_true")
    elif _is_list(parameter.annotation):
        command.add_argument(
            flag,
            dest=parameter.name,
            action="append",
            required=required,
            default=None if required else parameter.default,
            metavar="VALUE",
            help="repeat for each value",
        )
    else:
        command.add_argument(
            flag,
            dest=parameter.name,
            required=required,
            default=None if required else parameter.default,
            metavar="COLUMN" if parameter.annotation in (str, str | None) else "VALUE",
        )


def _is_list(annotation: Any) -> bool:
    """Whether ``annotation`` takes a list of values: a ``Sequence[...]``, alone or in a union."""
    parts = get_args(annotation) if isinstance(annotation, types.UnionType) else (annotation,)
    return any(get_origin(part) is collections.abc.Sequence for part in parts)
