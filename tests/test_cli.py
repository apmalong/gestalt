"""The ``gestalt`` command line, run end to end: arguments and stdin in; stdout, stderr and the
exit code out."""

import inspect
import io
import json
import os
import shutil
import subprocess
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import altair as alt
import pandas as pd
import pytest

import gestalt
from gestalt.cli import forms, main
from gestalt.palettes import BACKGROUND_COLORS

COMMAND = shutil.which("gestalt", path=str(Path(sys.executable).parent))
"""The installed ``gestalt`` entry point, beside the interpreter running the tests."""

SALES = """region,quarter,sales
East,1,10
East,2,14
East,3,13
West,1,8
West,2,9
West,3,12
"""
LATEST = "region,sales\nEast,13\nWest,12\n"


def gestalt_command(
    *args: str, stdin: str | bytes = SALES, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """``gestalt`` run with ``args``, reading ``stdin`` (text as UTF-8), with ``env`` added to the
    environment; its output decoded as UTF-8."""
    ran = gestalt_bytes(*args, stdin=stdin, env=env)
    return subprocess.CompletedProcess(
        ran.args, ran.returncode, ran.stdout.decode(), ran.stderr.decode()
    )


def gestalt_bytes(
    *args: str, stdin: str | bytes, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[bytes]:
    """``gestalt`` run with ``args``, reading ``stdin`` (text as UTF-8), with ``env`` added to the
    environment; its output left as bytes."""
    assert COMMAND is not None, "the gestalt entry point is not installed: run uv sync"
    return subprocess.run(
        [COMMAND, *args],
        input=stdin.encode() if isinstance(stdin, str) else stdin,
        capture_output=True,
        timeout=120,
        check=False,
        env={**os.environ, **(env or {})},
    )


def spec(stdout: str) -> Any:
    """The one line of JSON a Form Command writes."""
    assert stdout.endswith("\n") and stdout.count("\n") == 1 and "\r" not in stdout
    return json.loads(stdout)


def test_a_form_command_writes_the_spec_the_form_builds() -> None:
    drawn = gestalt_command("lines", "--x", "quarter", "--y", "sales", "--series", "region")

    assert (drawn.returncode, drawn.stderr) == (0, "")
    gestalt.use_theme()
    expected = gestalt.lines(pd.read_csv(io.StringIO(SALES)), "quarter", "sales", series="region")
    assert spec(drawn.stdout) == expected.to_dict()


def test_every_form_has_a_command_whose_flags_mirror_its_parameters() -> None:
    for name, form in forms().items():
        usage = gestalt_command(name, "--help").stdout
        for parameter in list(inspect.signature(form).parameters)[1:]:
            assert "--" + parameter.replace("_", "-") in usage, (name, parameter)


def test_a_list_parameter_is_a_repeated_flag() -> None:
    scores = "kpi,actual,goal,poor,good\nRevenue,270,250,150,300\nProfit,22,27,20,30\n"
    ranges = ["--ranges", "poor", "--ranges", "good"]
    drawn = gestalt_command(
        "bullet", "--x", "actual", "--y", "kpi", "--target", "goal", *ranges, stdin=scores
    )

    assert (drawn.returncode, drawn.stderr) == (0, "")
    gestalt.use_theme()
    expected = gestalt.bullet(
        pd.read_csv(io.StringIO(scores)), "actual", "kpi", target="goal", ranges=["poor", "good"]
    )
    assert spec(drawn.stdout) == expected.to_dict()


def test_dark_draws_for_a_dark_background() -> None:
    light = spec(gestalt_command("bars", "--x", "sales", "--y", "region", stdin=LATEST).stdout)
    dark = spec(
        gestalt_command("bars", "--x", "sales", "--y", "region", "--dark", stdin=LATEST).stdout
    )

    assert light["config"]["background"] == BACKGROUND_COLORS["light"]
    assert dark["config"]["background"] == BACKGROUND_COLORS["dark"]


def test_a_fallback_draws_with_its_warning_on_stderr() -> None:
    many = "".join(f"S{s},{q},{s + q}\n" for s in range(8) for q in range(1, 4))
    drawn = gestalt_command(
        "lines", "--x", "quarter", "--y", "sales", "--series", "region",
        stdin="region,quarter,sales\n" + many,
    )  # fmt: skip

    assert drawn.returncode == 0
    assert drawn.stderr.startswith("lines() tells series apart by color: 8 series")
    assert drawn.stderr.endswith(
        "pass small_multiples=True to ask for this, or draw fewer series.\n"
    )
    assert "vconcat" in spec(drawn.stdout)


def test_a_chart_too_tall_to_bank_draws_with_its_warning_on_stderr() -> None:
    zigzag = "".join(f"{week},{10 * (week % 2)}\n" for week in range(12))
    drawn = gestalt_command("lines", "--x", "week", "--y", "sales", stdin="week,sales\n" + zigzag)

    assert drawn.returncode == 0
    assert drawn.stderr.startswith("lines() draws this chart ")
    assert "taller than the 11.0:1 arc-length banking suggests" in drawn.stderr
    assert "layer" in spec(drawn.stdout)


def test_a_refusal_writes_the_forms_message_on_stderr_and_nothing_on_stdout() -> None:
    refused = gestalt_command(
        "lines", "--x", "month", "--y", "sales", stdin=SALES.replace("region", "地域")
    )

    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr == (
        "lines() draws columns of the data: 'month' is not one; pick from 地域, quarter, sales.\n"
    )


def test_a_misused_command_exits_2() -> None:
    assert gestalt_command("lines", "--y", "sales").returncode == 2  # no --x
    assert gestalt_command("pie").returncode == 2
    assert gestalt_command().returncode == 2


def test_the_same_input_writes_the_same_spec() -> None:
    args = ("lines", "--x", "quarter", "--y", "sales", "--series", "region")

    assert gestalt_command(*args).stdout == gestalt_command(*args).stdout


def test_a_table_is_read_as_utf_8() -> None:
    drawn = gestalt_command("bars", "--x", "sales", "--y", "region", stdin=LATEST + "Zürich,9\n")

    assert drawn.returncode == 0
    assert "Zürich" in json.dumps(spec(drawn.stdout), ensure_ascii=False)


def test_a_column_of_iso_dates_is_read_as_dates() -> None:
    months = "month,sales\n2026-01-01,3\n2026-02-01,5\n2026-03-01,4\n"
    drawn = gestalt_command("lines", "--x", "month", "--y", "sales", stdin=months)

    assert drawn.returncode == 0
    table = pd.read_csv(io.StringIO(months), parse_dates=["month"])
    gestalt.use_theme()
    assert spec(drawn.stdout) == gestalt.lines(table, "month", "sales").to_dict()


def test_a_switch_turns_a_parameter_on() -> None:
    args = ("bars", "--x", "sales", "--y", "region", "--series", "quarter", "--small-multiples")
    drawn = gestalt_command(*args)

    assert drawn.returncode == 0
    gestalt.use_theme()
    table = pd.read_csv(io.StringIO(SALES))
    expected = gestalt.bars(table, "sales", "region", series="quarter", small_multiples=True)
    assert spec(drawn.stdout) == expected.to_dict()


def test_the_spec_holds_its_data_and_fetches_nothing() -> None:
    drawn = spec(gestalt_command("bars", "--x", "sales", "--y", "region", stdin=LATEST).stdout)

    assert '"url"' not in json.dumps(drawn)
    rows = [row for dataset in drawn["datasets"].values() for row in dataset]
    assert {"region": "East", "sales": 13} in rows


@pytest.mark.parametrize(
    ("stdin", "refusal"),
    [
        (b"", "gestalt reads a CSV table on stdin: stdin was empty; pipe a table in."),
        (
            b"region,sales\nEast,1,2\n",
            "gestalt reads a CSV table on stdin: a row holds more fields than the header names; "
            "fix the table.",
        ),
        (
            "region,sales\nZürich,1\n".encode("latin-1"),
            "gestalt reads a CSV table on stdin in UTF-8: it holds bytes that are not UTF-8; save "
            "the table as UTF-8.",
        ),
    ],
    ids=["empty", "ragged", "not utf-8"],
)
def test_a_table_that_cannot_be_read_is_refused(stdin: bytes, refusal: str) -> None:
    refused = gestalt_command("bars", "--x", "sales", "--y", "region", stdin=stdin)

    assert (refused.returncode, refused.stdout, refused.stderr) == (1, "", refusal + "\n")


YEARS = "region,year,sales\nEast,2026,10\nEast,2027,14\nWest,2026,8\nWest,2027,9\n"


def test_a_value_takes_the_type_of_the_column_it_names() -> None:
    args = ("dots", "--x", "sales", "--y", "region", "--series", "year", "--highlight", "2027")
    drawn = gestalt_command(*args, stdin=YEARS)

    assert (drawn.returncode, drawn.stderr) == (0, "")
    gestalt.use_theme()
    table = pd.read_csv(io.StringIO(YEARS))
    expected = gestalt.dots(table, "sales", "region", series="year", highlight=2027)
    assert spec(drawn.stdout) == expected.to_dict()


def test_a_date_takes_the_type_of_the_column_of_dates_it_names() -> None:
    months = "month,sales\n2026-01-01,3\n2026-02-01,5\n2026-03-01,4\n"
    args = ("bars", "--x", "month", "--y", "sales", "--highlight", "2026-02-01")
    drawn = gestalt_command(*args, stdin=months)

    assert (drawn.returncode, drawn.stderr) == (0, "")
    gestalt.use_theme()
    table = pd.read_csv(io.StringIO(months), parse_dates=["month"])
    expected = gestalt.bars(table, "month", "sales", highlight=pd.Timestamp("2026-02-01"))
    assert spec(drawn.stdout) == expected.to_dict()


def test_values_given_more_than_once_each_take_the_columns_type() -> None:
    args = ("dots", "--x", "sales", "--y", "region", "--series", "year")
    drawn = gestalt_command(*args, "--highlight", "2026", "--highlight", "2027", stdin=YEARS)

    assert (drawn.returncode, drawn.stderr) == (0, "")
    gestalt.use_theme()
    table = pd.read_csv(io.StringIO(YEARS))
    expected = gestalt.dots(table, "sales", "region", series="year", highlight=[2026, 2027])
    assert spec(drawn.stdout) == expected.to_dict()


def test_a_value_that_matches_nothing_gets_the_forms_own_refusal() -> None:
    args = ("dots", "--x", "sales", "--y", "region", "--series", "year", "--highlight", "2030")
    refused = gestalt_command(*args, stdin=YEARS)

    assert (refused.returncode, refused.stdout) == (1, "")
    table = pd.read_csv(io.StringIO(YEARS))
    with pytest.raises(gestalt.GestaltError) as api:
        gestalt.dots(table, "sales", "region", series="year", highlight=2030)
    assert refused.stderr == f"{api.value}\n"


def test_a_date_that_matches_nothing_gets_the_forms_own_refusal() -> None:
    months = "month,sales\n2026-01-01,3\n2026-02-01,5\n2026-03-01,4\n"
    args = ("bars", "--x", "month", "--y", "sales", "--highlight", "2030-01-01")
    refused = gestalt_command(*args, stdin=months)

    assert (refused.returncode, refused.stdout) == (1, "")
    table = pd.read_csv(io.StringIO(months), parse_dates=["month"])
    with pytest.raises(gestalt.GestaltError) as api:
        gestalt.bars(table, "month", "sales", highlight=pd.Timestamp("2030-01-01"))
    assert refused.stderr == f"{api.value}\n"


def test_a_whole_number_written_with_a_decimal_point_names_a_whole_number() -> None:
    args = ("dots", "--x", "sales", "--y", "region", "--series", "year", "--highlight", "2027.0")
    drawn = gestalt_command(*args, stdin=YEARS)

    assert (drawn.returncode, drawn.stderr) == (0, "")
    gestalt.use_theme()
    table = pd.read_csv(io.StringIO(YEARS))
    expected = gestalt.dots(table, "sales", "region", series="year", highlight=2027)
    assert spec(drawn.stdout) == expected.to_dict()


def test_a_date_alone_falls_in_the_time_zone_of_its_column() -> None:
    times = "day,sales\n2026-02-01T00:00:00Z,3\n2026-02-02T00:00:00Z,5\n2026-02-03T00:00:00Z,4\n"
    args = ("bars", "--x", "day", "--y", "sales", "--highlight", "2026-02-02")
    drawn = gestalt_command(*args, stdin=times)

    assert (drawn.returncode, drawn.stderr) == (0, "")
    gestalt.use_theme()
    table = pd.read_csv(io.StringIO(times))
    table["day"] = pd.to_datetime(table["day"], format="ISO8601")
    expected = gestalt.bars(table, "day", "sales", highlight=pd.Timestamp("2026-02-02", tz="UTC"))
    assert spec(drawn.stdout) == expected.to_dict()


BARS = ("bars", "--x", "sales", "--y", "region")
"""A Command that reads ``LATEST``."""
LATEST_JSON = '[{"region": "East", "sales": 13}, {"region": "West", "sales": 12}]'
LATEST_LINES = '{"region": "East", "sales": 13}\n{"region": "West", "sales": 12}\n'


def parquet(csv: str) -> bytes:
    """``csv`` as a Parquet file."""
    buffer = io.BytesIO()
    pd.read_csv(io.StringIO(csv)).to_parquet(buffer)
    return buffer.getvalue()


@pytest.mark.parametrize("name", ["latest.csv", "latest.txt"])
def test_a_command_reads_the_file_it_is_given(tmp_path: Path, name: str) -> None:
    table = tmp_path / name
    table.write_text(LATEST, encoding="utf-8")

    drawn = gestalt_command(*BARS, str(table), stdin="")

    assert (drawn.returncode, drawn.stderr) == (0, "")
    assert drawn.stdout == gestalt_command(*BARS, stdin=LATEST).stdout


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("latest.json", LATEST_JSON),
        ("latest.json", LATEST_LINES),
        ("latest.jsonl", LATEST_LINES),
        ("latest.ndjson", LATEST_LINES),
        ("latest.parquet", parquet(LATEST)),
        ("latest", LATEST_JSON),
        ("latest", parquet(LATEST)),
    ],
    ids=[
        "json",
        "json lines",
        "jsonl",
        "ndjson",
        "parquet",
        "json, no extension",
        "parquet, no extension",
    ],
)
def test_json_and_parquet_files_draw_as_their_csv_does(
    tmp_path: Path, name: str, content: str | bytes
) -> None:
    table = tmp_path / name
    table.write_bytes(content.encode() if isinstance(content, str) else content)

    drawn = gestalt_command(*BARS, str(table), stdin="")

    assert (drawn.returncode, drawn.stderr) == (0, "")
    assert drawn.stdout == gestalt_command(*BARS, stdin=LATEST).stdout


@pytest.mark.parametrize(
    "stdin",
    [LATEST_JSON, LATEST_LINES, "\ufeff" + LATEST_JSON, parquet(LATEST)],
    ids=["json", "json lines", "json after a byte order mark", "parquet"],
)
def test_json_and_parquet_on_stdin_are_told_from_csv_by_their_content(stdin: str | bytes) -> None:
    drawn = gestalt_command(*BARS, stdin=stdin)

    assert (drawn.returncode, drawn.stderr) == (0, "")
    assert drawn.stdout == gestalt_command(*BARS, stdin=LATEST).stdout


def test_dates_in_json_are_read_as_dates() -> None:
    months = '[{"month": "2026-01-01", "sales": 3}, {"month": "2026-02-01", "sales": 5}]'
    csv = "month,sales\n2026-01-01,3\n2026-02-01,5\n"
    args = ("lines", "--x", "month", "--y", "sales")

    drawn = gestalt_command(*args, stdin=months)

    assert (drawn.returncode, drawn.stderr) == (0, "")
    assert drawn.stdout == gestalt_command(*args, stdin=csv).stdout


@pytest.mark.parametrize("y", ["sales", "price"], ids=["dates and decimals undrawn", "drawn"])
def test_dates_and_decimals_in_parquet_draw_as_their_csv_does(y: str) -> None:
    table = pd.DataFrame(
        {
            "month": [date(2026, 1, 1), date(2026, 2, 1), date(2026, 3, 1), None],
            "at": pd.to_datetime(["2026-01-01", "2026-02-01", "2026-03-01", "2026-04-01"]),
            "price": [Decimal("3.10"), None, Decimal("5.25"), Decimal("4.50")],
            "sales": [3.5, 5.5, 4.5, 6.5],
        }
    )
    if y == "price":
        table = table.dropna(subset="month")
    buffer = io.BytesIO()
    table.to_parquet(buffer)
    args = ("lines", "--x", "month" if y == "price" else "at", "--y", y)

    drawn = gestalt_command(*args, stdin=buffer.getvalue())

    assert (drawn.returncode, drawn.stderr) == (0, "")
    assert drawn.stdout == gestalt_command(*args, stdin=table.to_csv(index=False)).stdout


def test_parquet_without_pyarrow_is_refused_with_the_install_command(tmp_path: Path) -> None:
    hidden = tmp_path / "pyarrow"  # a pyarrow that cannot be imported, ahead of the real one
    hidden.mkdir()
    (hidden / "__init__.py").write_text('raise ImportError("no pyarrow")\n')

    refused = gestalt_command(*BARS, stdin=parquet(LATEST), env={"PYTHONPATH": str(tmp_path)})

    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr == (
        "gestalt reads a Parquet table on stdin: pyarrow is not installed; install the extra: "
        'pip install "gestalt[parquet] @ git+https://github.com/apmalong/gestalt"\n'
    )


def test_a_file_that_does_not_exist_is_a_misuse(tmp_path: Path) -> None:
    misused = gestalt_command(*BARS, str(tmp_path / "missing.csv"), stdin="")

    assert misused.returncode == 2
    assert "missing.csv" in misused.stderr


@pytest.mark.parametrize("stdin", ["[1, 2", "[1, 2]"], ids=["malformed", "scalars"])
def test_json_that_is_not_a_table_is_refused(stdin: str) -> None:
    refused = gestalt_command(*BARS, stdin=stdin)

    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr == (
        "gestalt reads a JSON table on stdin: it is neither an array of records nor one record "
        "per line; fix the table.\n"
    )


def test_an_empty_file_is_refused(tmp_path: Path) -> None:
    table = tmp_path / "empty.csv"
    table.write_text("")

    refused = gestalt_command(*BARS, str(table), stdin="")

    assert (refused.returncode, refused.stdout) == (1, "")
    assert (
        refused.stderr
        == f"gestalt reads a CSV table from {table}: the file is empty; write a table to it.\n"
    )


def test_json_keeps_its_types() -> None:
    codes = '[{"zip": "02134", "sales": 13}, {"zip": "10001", "sales": 12}]'
    drawn = gestalt_command("bars", "--x", "sales", "--y", "zip", stdin=codes)

    assert (drawn.returncode, drawn.stderr) == (0, "")
    rows = [row for dataset in spec(drawn.stdout)["datasets"].values() for row in dataset]
    assert {"zip": "02134", "sales": 13} in rows


@pytest.mark.parametrize(
    ("stdin", "reason"),
    [
        ("[]", "it holds no records"),
        (
            '[{"region": {"name": "East"}, "sales": 13}]',
            "a value in 'region' is an object or a list",
        ),
        (
            '{"region": {"0": "East"}, "sales": {"0": 13}}',
            "a value in 'region' is an object or a list",
        ),
    ],
    ids=["empty", "nested", "column-oriented"],
)
def test_json_that_is_not_a_table_of_values_is_refused(stdin: str, reason: str) -> None:
    refused = gestalt_command(*BARS, stdin=stdin)

    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr.startswith(f"gestalt reads a JSON table on stdin: {reason}; ")


def test_a_directory_is_a_misuse(tmp_path: Path) -> None:
    misused = gestalt_command(*BARS, str(tmp_path), stdin="")

    assert misused.returncode == 2
    assert misused.stderr.startswith("usage: gestalt bars")
    assert f"cannot read {tmp_path}" in misused.stderr


def labelled(names: dict[str, int], width: int | str = 200) -> alt.Chart:
    """Text marks naming each of ``names`` at its x, on a scale from 0, one row high."""
    rows = pd.DataFrame({"x": names.values(), "y": 1, "name": names.keys()})
    chart = alt.Chart(rows).mark_text().encode(x="x:Q", y="y:Q", text="name:N")
    sized: alt.Chart = chart.properties(width=width, height=100)
    return sized


@pytest.mark.parametrize(
    ("drawn", "table"),
    [
        (BARS, LATEST),
        (
            ("lines", "--x", "quarter", "--y", "sales", "--series", "region", "--small-multiples"),
            SALES,
        ),
    ],
    ids=["bars", "small multiples"],
)
def test_check_passes_a_passing_spec_through_unchanged(drawn: tuple[str, ...], table: str) -> None:
    made = gestalt_command(*drawn, stdin=table)

    checked = gestalt_command("check", stdin=made.stdout)

    assert (checked.returncode, checked.stderr) == (0, "")
    assert checked.stdout == made.stdout


def test_check_writes_each_problem_on_a_line_of_stderr_and_nothing_on_stdout() -> None:
    chart = labelled({"East": 1, "North": 1})  # one drawn on the other
    (overlap,) = gestalt.check(chart)

    checked = gestalt_command("check", stdin=chart.to_json())

    assert (checked.returncode, checked.stdout) == (1, "")
    assert checked.stderr == (
        "gestalt check found overlap (label 'East', label 'North'): "
        f"measured {overlap.measured:g}, threshold 0; change what it names.\n"
    )


def test_check_measures_a_chart_that_fills_its_container_at_each_width() -> None:
    # "Central" and "Northeast", their anchors half the width apart, fit at 390px and 1280px
    # but not at 60px.
    chart = labelled({"Central": 1, "Northeast": 2}, width="container")
    (overlap,) = gestalt.check(chart, widths=60)

    default = gestalt_command("check", stdin=chart.to_json())
    narrow = gestalt_command("check", "--width", "60", "--width", "600", stdin=chart.to_json())

    assert (default.returncode, default.stderr) == (0, "")
    assert (narrow.returncode, narrow.stdout) == (1, "")
    assert narrow.stderr == (
        "gestalt check found overlap (label 'Central', label 'Northeast') at 60px: "
        f"measured {overlap.measured:g}, threshold 0; change what it names.\n"
    )


@pytest.mark.parametrize(
    ("stdin", "reason"),
    [
        ("", "stdin was empty; pipe a Spec in."),
        ("region,sales\n", "it is not JSON; pipe in a Spec, such as a Form Command writes."),
        (
            '{"region": "East"}',
            "it is not a whole Vega-Lite chart, its data included; pipe in a Spec, such as a "
            "Form Command writes.",
        ),
        (
            json.dumps({**labelled({"East": 1}).to_dict(), "data": {"url": "https://example.com"}}),
            "it loads from a URL; pipe in a Spec, such as a Form Command writes.",
        ),
        (
            json.dumps(
                {
                    "data": {"values": [{"x": 1, "url": "https://example.com/a.png"}]},
                    "mark": "image",
                    "encoding": {
                        "x": {"field": "x", "type": "quantitative"},
                        "url": {"field": "url"},
                    },
                }
            ),
            "it loads from a URL; pipe in a Spec, such as a Form Command writes.",
        ),
    ],
    ids=["empty", "not JSON", "not Vega-Lite", "loads its data", "loads an image"],
)
def test_check_refuses_what_is_not_a_spec(stdin: str, reason: str) -> None:
    refused = gestalt_command("check", stdin=stdin)

    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr == f"gestalt check reads a Spec on stdin: {reason}\n"


@pytest.mark.parametrize("width", ["0", "wide"])
def test_check_at_a_width_that_is_not_a_whole_number_of_pixels_is_a_misuse(width: str) -> None:
    misused = gestalt_command("check", "--width", width, stdin=labelled({"East": 1}).to_json())

    assert (misused.returncode, misused.stdout) == (2, "")
    assert misused.stderr.startswith("usage: gestalt check")


def test_check_passes_a_spec_with_a_column_named_url() -> None:
    rows = pd.DataFrame({"x": [1], "y": [1], "name": ["East"], "url": ["https://example.com"]})
    chart = alt.Chart(rows).mark_text().encode(x="x:Q", y="y:Q", text="name:N", href="url:N")

    checked = gestalt_command("check", stdin=chart.properties(width=200, height=100).to_json())

    assert (checked.returncode, checked.stderr) == (0, "")


def rendered(spec: str, *args: str) -> subprocess.CompletedProcess[bytes]:
    """``gestalt render`` run with ``args``, reading ``spec``; its stdout left as bytes."""
    return gestalt_bytes("render", *args, stdin=spec)


def svg_width(svg: bytes) -> str:
    """The width an SVG document declares on its root element."""
    root = svg.decode().split(">", 1)[0]
    return root.split(' width="', 1)[1].split('"', 1)[0]


def bars_spec() -> str:
    """The Spec of a bar chart, which fills its container, as the bars Command writes it."""
    return gestalt_command(*BARS, stdin=LATEST).stdout


def test_render_svg_draws_a_chart_that_fills_its_container_640px_wide() -> None:
    drawn = rendered(bars_spec(), "svg")

    assert (drawn.returncode, drawn.stderr) == (0, b"")
    assert drawn.stdout.startswith(b"<svg") and svg_width(drawn.stdout) == "640"


def test_render_draws_at_the_width_given() -> None:
    assert svg_width(rendered(bars_spec(), "svg", "--width", "390").stdout) == "390"


def test_render_draws_a_chart_of_its_own_size_at_that_size() -> None:
    sized = labelled({"East": 1}).to_json()

    own, given = rendered(sized, "svg"), rendered(sized, "svg", "--width", "390")

    assert own.stdout == given.stdout and svg_width(own.stdout) != "640"


def test_render_png_draws_at_twice_the_width() -> None:
    drawn = rendered(bars_spec(), "png")

    assert (drawn.returncode, drawn.stderr) == (0, b"")
    assert drawn.stdout.startswith(b"\x89PNG\r\n\x1a\n")
    assert int.from_bytes(drawn.stdout[16:20], "big") == 1280  # the header's width


def test_render_pdf_writes_a_pdf() -> None:
    drawn = rendered(bars_spec(), "pdf")

    assert (drawn.returncode, drawn.stderr) == (0, b"")
    assert drawn.stdout.startswith(b"%PDF-")


def test_render_html_writes_a_page_that_loads_nothing() -> None:
    drawn = rendered(bars_spec(), "html")

    assert (drawn.returncode, drawn.stderr) == (0, b"")
    page = drawn.stdout.decode()
    assert "<html" in page and "<script src=" not in page and "<link" not in page


@pytest.mark.parametrize("kind", ["svg", "png", "html"])
def test_render_writes_the_same_bytes_for_the_same_spec(kind: str) -> None:
    spec = bars_spec()

    first, second = rendered(spec, kind), rendered(spec, kind)

    assert first.returncode == second.returncode == 0
    assert first.stdout == second.stdout


def test_render_sits_at_the_end_of_a_pipe() -> None:
    checked = gestalt_command("check", stdin=bars_spec())

    drawn = rendered(checked.stdout, "svg")

    assert drawn.returncode == 0 and drawn.stdout.startswith(b"<svg")


def test_render_refuses_what_is_not_a_spec() -> None:
    refused = rendered("region,sales\n", "svg")

    assert (refused.returncode, refused.stdout) == (1, b"")
    assert refused.stderr.decode() == (
        "gestalt render reads a Spec on stdin: it is not JSON; pipe in a Spec, such as a Form "
        "Command writes.\n"
    )


@pytest.mark.parametrize(
    "args", [(), ("jpeg",), ("svg", "--width", "0")], ids=["no format", "jpeg", "width 0"]
)
def test_render_misused_exits_2(args: tuple[str, ...]) -> None:
    misused = rendered(bars_spec(), *args)

    assert (misused.returncode, misused.stdout) == (2, b"")
    assert misused.stderr.decode().startswith("usage: gestalt render")


def test_render_draws_each_part_of_a_combined_chart_in_a_container_that_wide() -> None:
    whole = json.loads(bars_spec())
    top = {"$schema", "autosize", "config", "datasets", "usermeta"}  # only a whole Spec holds these
    part = {k: v for k, v in whole.items() if k not in top}
    kept = {"$schema", "config", "datasets"} & whole.keys()  # built by hand: it asks for no fit
    side_by_side = {**{k: whole[k] for k in kept}, "hconcat": [part, part]}

    drawn = rendered(json.dumps(side_by_side), "svg", "--width", "300")

    assert drawn.returncode == 0
    assert float(svg_width(drawn.stdout)) > 600  # two parts, each 300px and its axis


BROKEN = json.dumps(
    {
        "data": {"values": [{"a": 1}]},
        "transform": [{"calculate": "foo(", "as": "b"}],
        "mark": "point",
        "encoding": {"x": {"field": "a", "type": "quantitative"}},
    }
)
"""A Spec that is Vega-Lite, but whose expression vl-convert cannot parse."""


@pytest.mark.parametrize("command", [("check",), ("render", "svg")], ids=["check", "render"])
def test_a_spec_vl_convert_cannot_draw_is_refused(command: tuple[str, ...]) -> None:
    refused = gestalt_bytes(*command, stdin=BROKEN)

    assert (refused.returncode, refused.stdout) == (1, b"")
    assert refused.stderr.decode() == (
        f"gestalt {command[0]} reads a Spec on stdin: vl-convert cannot draw it "
        "(Error: Unexpected end of input); fix the Spec.\n"
    )


def drawn_spec(*args: str, stdin: str = SALES) -> str:
    """The Spec a Form Command writes, as its one line."""
    drawn = gestalt_command(*args, stdin=stdin)
    assert drawn.returncode == 0, drawn.stderr
    return drawn.stdout


TREND = ("lines", "--x", "quarter", "--y", "sales", "--series", "region", "--title", "Trend")
LAST = ("bars", "--x", "sales", "--y", "region", "--title", "Latest")


def test_dashboard_arranges_the_specs_on_stdin_as_dashboard_does() -> None:
    stdin = drawn_spec(*TREND) + drawn_spec(*LAST, stdin=LATEST)

    arranged = gestalt_command("dashboard", "--title", "Sales", stdin=stdin)

    assert (arranged.returncode, arranged.stderr) == (0, "")
    gestalt.use_theme()
    sales, latest = pd.read_csv(io.StringIO(SALES)), pd.read_csv(io.StringIO(LATEST))
    expected = gestalt.dashboard(
        gestalt.lines(sales, "quarter", "sales", series="region", title="Trend"),
        gestalt.bars(latest, "sales", "region", title="Latest"),
        title="Sales",
    )
    assert inlined(spec(arranged.stdout)) == inlined(expected.to_dict())


def inlined(chart: dict[str, Any]) -> Any:
    """``chart`` with each named dataset written where it is named: Altair names a part's data
    in one Spec and writes it in place in another, and both draw the same."""
    datasets = chart.get("datasets", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, list):
            return [resolve(item) for item in node]
        if not isinstance(node, dict):
            return node
        found = {key: resolve(value) for key, value in node.items() if key != "datasets"}
        name = node.get("data", {}).get("name") if isinstance(node.get("data"), dict) else None
        return found | ({"data": {"values": datasets[name]}} if name in datasets else {})

    return resolve(chart)


def test_dashboard_reads_the_files_it_is_given_in_the_order_given(tmp_path: Path) -> None:
    (tmp_path / "trend.json").write_text(drawn_spec(*TREND), encoding="utf-8")
    (tmp_path / "latest.json").write_text(drawn_spec(*LAST, stdin=LATEST), encoding="utf-8")
    given = [str(tmp_path / "latest.json"), str(tmp_path / "trend.json")]

    arranged = gestalt_command("dashboard", *given, stdin="")

    assert (arranged.returncode, arranged.stderr) == (0, "")
    rows = spec(arranged.stdout)["vconcat"]
    assert [row["title"]["text"] for row in rows] == ["Latest", "Trend"]


def test_a_dashboard_given_to_dashboard_is_a_section() -> None:
    regions = gestalt_command("dashboard", "--title", "Regions", stdin=drawn_spec(*TREND)).stdout
    goals = drawn_spec(*LAST, stdin=LATEST)

    arranged = gestalt_command("dashboard", "--title", "Sales", stdin=regions + goals)

    assert (arranged.returncode, arranged.stderr) == (0, "")
    assert spec(arranged.stdout)["usermeta"] == {"gestalt": {"sections": 1}}


def test_dashboard_refuses_as_dashboard_does() -> None:
    plain = json.dumps(
        alt.Chart(pd.DataFrame({"a": [1, 2]})).mark_point().encode(x="a:Q").to_dict()
    )

    refused = gestalt_command("dashboard", stdin=drawn_spec(*TREND) + plain + "\n")

    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr == (
        "dashboard() arranges Forms: part 2 is not a chart a Form or dashboard() drew; draw it "
        "with a Form.\n"
    )


@pytest.mark.parametrize(
    ("stdin", "reason"),
    [
        ("", "gestalt dashboard reads Specs on stdin: stdin was empty; pipe a Spec in."),
        (
            "not json\n",
            "gestalt dashboard reads Specs on stdin: line 1 is not JSON; pipe in a "
            "Spec, such as a Form Command writes.",
        ),
    ],
)
def test_dashboard_refuses_what_is_not_a_spec(stdin: str, reason: str) -> None:
    refused = gestalt_command("dashboard", stdin=stdin)

    assert (refused.returncode, refused.stdout, refused.stderr) == (1, "", reason + "\n")


def test_dashboard_given_a_file_that_does_not_exist_is_a_misuse(tmp_path: Path) -> None:
    missing = gestalt_command("dashboard", str(tmp_path / "nope.json"), stdin="")

    assert (missing.returncode, missing.stdout) == (2, "")
    assert "cannot read" in missing.stderr


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        ("", "the file is empty; write a Spec to it."),
        ('{"data": {"url": "https://example.com/a.csv"}, "mark": "point"}',
         "it loads from a URL; write a Spec to it, such as a Form Command writes."),
    ],
)  # fmt: skip
def test_dashboard_refuses_a_file_that_holds_no_spec_it_can_use(
    tmp_path: Path, content: str, reason: str
) -> None:
    given = tmp_path / "part.json"
    given.write_text(content, encoding="utf-8")

    refused = gestalt_command("dashboard", str(given), stdin="")

    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr == f"gestalt dashboard reads a Spec from {given}: {reason}\n"


def test_dashboard_refuses_a_forms_spec_that_cannot_be_drawn() -> None:
    drawn = gestalt.bars(pd.read_csv(io.StringIO(LATEST)), "sales", "region").to_dict()
    drawn["transform"] = [{"filter": "datum.sales >"}]

    refused = gestalt_command("dashboard", stdin=json.dumps(drawn))

    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr.startswith(
        "gestalt dashboard reads Specs on stdin: vl-convert cannot draw them ("
    )
    assert refused.stderr.endswith("); fix the Spec.\n") and refused.stderr.count("\n") == 1


def test_an_error_that_is_no_refusal_is_not_reported_as_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(data: pd.DataFrame, x: str, y: str) -> None:
        raise ValueError("a bug in the Form")

    monkeypatch.setattr(gestalt, "lines", broken)
    table = tmp_path / "sales.csv"
    table.write_text(SALES, encoding="utf-8")

    with pytest.raises(ValueError, match="a bug in the Form"):
        main(["lines", "--x", "quarter", "--y", "sales", str(table)])

    assert capsys.readouterr().err == ""
    assert alt.theme.active == "default"


def test_a_table_of_only_a_byte_order_mark_is_empty() -> None:
    refused = gestalt_command("lines", "--x", "a", "--y", "b", stdin="\ufeff\n")

    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr == (
        "gestalt reads a CSV table on stdin: stdin was empty; pipe a table in.\n"
    )


@pytest.mark.parametrize("command", ["check", "dashboard"])
def test_an_error_in_reading_a_spec_is_not_blamed_on_the_spec(
    command: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(*_: object, **__: object) -> None:
        raise ValueError("a bug in gestalt")

    given = json.dumps(gestalt.bars(pd.read_csv(io.StringIO(LATEST)), "sales", "region").to_dict())
    monkeypatch.setattr(gestalt, command, broken)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(given.encode())))

    with pytest.raises(ValueError, match="a bug in gestalt"):
        main([command])

    assert capsys.readouterr().err == ""
