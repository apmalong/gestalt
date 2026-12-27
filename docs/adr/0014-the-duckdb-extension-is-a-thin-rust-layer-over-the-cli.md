# The DuckDB extension is a thin Rust layer over the CLI

People who work in SQL should get a Form from a query without leaving it. A DuckDB extension named
`gestalt` adds a `COPY` format that hands the query's rows to the `gestalt` command line and writes
what comes back:

```sql
COPY (SELECT month, region, sum(sales) AS sales FROM orders GROUP BY ALL)
TO 'sales.svg' (FORMAT gestalt, form 'lines', x 'month', y 'sales', series 'region');
```

**It calls the Commands.** The extension runs a Form Command, then `gestalt render` in the format
the file's name ends in (`.svg`, `.png`, `.pdf`, `.html`), or writes the Spec itself for `.json`. The
options are the Command's flags, by the same names. A refusal becomes a DuckDB error with the same
message, and no file is written. Every rule about charts stays in Python, where the Forms and
`check()` are; this is the caller ADR 0012 made the Commands for.

**It is Rust.** DuckDB loads an extension as a compiled library, so the layer that plugs in cannot
practically be Python. DuckDB's templates are for C++, C and Rust. The Rust one needs no build of
DuckDB and comes with a working `COPY` format; the C one is marked experimental.

**It lives in this repo and ships apart from the Python package.** The source goes in
`extensions/duckdb/`, so one PR changes and tests a Command and its caller together. The binary
goes out through DuckDB's community extensions, whose build takes a folder of a repo
(`build_directory`), and not in the wheel. A binary fits one platform and one exact version of
DuckDB, so carrying it would turn gestalt's one wheel into many and tie its releases to DuckDB's;
and DuckDB refuses an extension not signed by its own repositories unless told otherwise.

**Rows go over as JSON lines, with `DECIMAL` cast to `DOUBLE`.** Measured with DuckDB 2.0.1:

| Column | CSV | Parquet | JSON lines |
|---|---|---|---|
| `DATE` | drawn | drawn | drawn |
| `DECIMAL`, so the `sum` of one | drawn | drawn | refused: DuckDB's shell writes it as text |
| Text of digits, such as `'001'` | read as the number 1 | stays text | stays text |

CSV loses text of digits, which nothing downstream can put back. Parquet keeps all three, but
gestalt reads it only with pyarrow, the `parquet` extra, and the extension would have to write it.
JSON lines needs neither, only the one cast.

## Considered options

- A port of the Forms and `check()` to Rust: one install, and it could run in the browser, but it
  would be a second copy of every rule to keep in step.
- Python functions registered on a DuckDB connection: they exist only in that Python process, where
  a Form already takes the query's DataFrame.
- The community `python_udf` extension, which embeds Python: a third party between gestalt and
  DuckDB, with no `COPY` format.
- No extension, only a pipe from DuckDB's shell: it works today and is documented in "Build a chart
  in a pipeline", but it does not reach SQL scripts or DuckDB's other clients.

## Consequences

- The user installs two things, the Python package and the extension. When the `gestalt` command is
  not on the `PATH`, the error says how to install it.
- Running a program is external access, so the extension refuses when DuckDB's
  `enable_external_access` is off.
- It does not run in DuckDB's browser build, which cannot start a program.
- Each chart starts Python twice, which takes seconds, not milliseconds.
- The template builds on DuckDB's C API v2, not yet marked stable, so each DuckDB release needs a
  new build.
- CI gains a Rust job, run when the extension or `src/` changes.
