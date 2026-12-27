"""Read a table a Command is given, as CSV, JSON or Parquet (ADR 0012)."""

import codecs
import io
import warnings
from pathlib import Path

import pandas as pd

from gestalt.errors import GestaltError
from gestalt.fields import as_drawn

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


def load_table(raw: bytes, name: str | None) -> pd.DataFrame:
    """The table in ``raw``, read from the file ``name`` or, when ``None``, from stdin.

    It is CSV, JSON or Parquet, told by the file's extension or else by the content; text read as
    UTF-8 whatever the platform's code page; ISO 8601 dates read as dates. A table that cannot be
    read is refused.
    """
    kind = _EXTENSIONS.get(Path(name).suffix.lower(), "") if name else ""
    kind = kind or _sniffed(raw)
    where = "on stdin" if name is None else f"from {name}"
    refusal = f"gestalt reads a {kind} table {where}"
    if not raw.removeprefix(codecs.BOM_UTF8).strip():
        raise GestaltError(
            f"{refusal}: stdin was empty; pipe a table in."
            if name is None
            else f"{refusal}: the file is empty; write a table to it."
        )
    return _with_dates(_READERS[kind](raw, refusal))


def _sniffed(raw: bytes) -> str:
    """The format of ``raw`` by its content.

    It goes by Parquet's magic bytes, JSON's leading ``[`` or ``{``, else CSV.
    """
    if raw.startswith(b"PAR1"):
        return "Parquet"
    return "JSON" if raw.lstrip(b"\xef\xbb\xbf \t\r\n")[:1] in (b"[", b"{") else "CSV"


def _text(raw: bytes, refusal: str) -> str:
    """``raw`` read as UTF-8, with or without a byte order mark."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise GestaltError(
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
        raise GestaltError(
            f"{refusal}: a row holds more fields than the header names; fix the table."
        ) from None


def _read_json(raw: bytes, refusal: str) -> pd.DataFrame:
    """The JSON table ``raw``: an array of records, or one record per line.

    Each value is a string, number, bool or null, read as the type JSON gives it (``"02134"`` stays
    text).
    """
    text = _text(raw, refusal)
    lines = text.lstrip()[:1] == "{"
    try:
        table = pd.read_json(io.StringIO(text), lines=lines, dtype=False, convert_dates=False)
    except ValueError:
        table = None
    # Scalars get numbers for column names.
    if table is None or not all(isinstance(name, str) for name in table.columns):
        raise GestaltError(
            f"{refusal}: it is neither an array of records nor one record per line; fix the table."
        )
    if table.empty:
        raise GestaltError(f"{refusal}: it holds no records; give it at least one.")
    for name in table.columns:
        if table[name].map(lambda value: isinstance(value, dict | list)).any():
            raise GestaltError(
                f"{refusal}: a value in {name!r} is an object or a list; flatten the records to "
                "one value per field."
            )
    return table


def _read_parquet(raw: bytes, refusal: str) -> pd.DataFrame:
    """The Parquet table ``raw``, read with pyarrow, the ``parquet`` extra.

    Its columns are read ``as_drawn``, so a value given as a flag takes the type the Form will see.
    """
    try:
        table = pd.read_parquet(io.BytesIO(raw), engine="pyarrow")
    except ImportError:
        raise GestaltError(
            f"{refusal}: pyarrow is not installed; install the extra: {_INSTALL_PARQUET}"
        ) from None
    except (ValueError, OSError):
        raise GestaltError(
            f"{refusal}: it is not a Parquet file pyarrow can read; fix the file."
        ) from None
    return as_drawn(table)


_READERS = {"CSV": _read_csv, "JSON": _read_json, "Parquet": _read_parquet}
"""How each format a Command reads is read."""


def _with_dates(table: pd.DataFrame) -> pd.DataFrame:
    """``table`` with each column of text that holds only ISO 8601 dates read as dates.

    A CSV carries no types, so its dates and times arrive as text. Only ISO 8601 is read, so
    ``01/02/2026`` (January or February) is never guessed.
    """
    dates = {}
    for name in table.columns:
        column = table[name]
        if pd.api.types.is_string_dtype(column) and column.notna().any():
            try:
                dates[name] = pd.to_datetime(column, format="ISO8601")
            except (ValueError, TypeError):
                continue
    return table.assign(**dates)
