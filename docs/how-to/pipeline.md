# Build a chart in a pipeline

The `gestalt` command line does each job in its own Command:

- a Form Command makes a Spec from a table
- `gestalt check` checks the Spec
- `gestalt dashboard` arranges several Specs into one Dashboard
- `gestalt render` turns it into an image or a page

Each Command reads stdin and writes stdout, so you join them with pipes the way you would any other Unix tool. [Command line](../reference/cli.md) lists every Command and flag.

`sales.csv` holds five regions' monthly sales index over two years, in the columns `month`, `region` and `Sales index`. `last_month.csv` holds their sales index in the last month.

## Draw, check and render

A Form Command takes the Form's parameters as flags, named as in Python (`small_multiples=` is `--small-multiples`). It reads the table from a file named as its argument, or from stdin, as CSV, JSON or Parquet. `gestalt check` passes a Spec through unchanged if it follows the layout rules, and `gestalt render` writes the file:

```pipeline
gestalt lines --x month --y "Sales index" --series region < sales.csv \
  | gestalt check | gestalt render svg > chart.svg
```

`render` draws a chart that fills its container at 640px wide. `--width` changes that. `png` renders at twice the size for sharp screens, `pdf` writes a PDF, and `html` writes a page that loads nothing from the web. `render` takes no theme flag, because the Spec carries its look. To draw for a dark background, give the Form Command `--dark`:

```pipeline
gestalt bars --x "Sales index" --y region --highlight North --dark \
  < last_month.csv | gestalt render png > bars.png
```

## Draw a DuckDB query

[DuckDB](https://duckdb.org/)'s shell writes a query's result as CSV with `-csv`, so a query pipes straight into a Form Command. Here `shop.db` holds a table `orders` with the columns `ordered_on`, `region` and `amount`:

```sh
duckdb -readonly shop.db -csv -c "
  SELECT date_trunc('month', ordered_on) AS month, region, sum(amount) AS sales
  FROM orders GROUP BY ALL" \
  | gestalt lines --x month --y sales --series region | gestalt render svg > sales.svg
```

CSV carries no types, so a code such as `00123` is read as the number 123. When a column holds codes, use `-jsonlines` instead of `-csv`, which keeps text as text, and cast any `DECIMAL` to `DOUBLE` in the query, such as `sum(amount)::DOUBLE`, since DuckDB writes a `DECIMAL` to JSON as text.

## Make a Dashboard

`gestalt dashboard` arranges Specs into one Dashboard, as [`dashboard()`](../reference/dashboard.md) does: one part to a row, in the order given, most important first. Write each part's Spec to a file, then name the files in that order:

```pipeline
gestalt lines --x month --y "Sales index" --series region --title "Sales index by month" \
  < sales.csv > trend.json
gestalt bars --x "Sales index" --y region --title "Last month" < last_month.csv > latest.json
gestalt dashboard trend.json latest.json --title Sales | gestalt render svg > dashboard.svg
```

With no files named, it reads one Spec on each line of stdin, the way Form Commands write them, so `(gestalt lines … < sales.csv; gestalt bars … < last_month.csv) | gestalt dashboard` works in bash. A Dashboard's Spec given as a part is a Section. `gestalt dashboard` refuses what `dashboard()` refuses, with the same message.

## Read a refusal

When gestalt refuses, the Command writes nothing on stdout. It gives the same message as the Python API on stderr and exits 1, so a script can test the exit code. In a pipe, the next Command then reads an empty stdin and refuses too; in bash, `set -o pipefail` makes the pipe exit with the first failure. Here `highlight=` names a region the data does not hold:

```{.pipeline fails="on purpose"}
gestalt lines --x month --y "Sales index" --series region --highlight Nowhere \
  < sales.csv | gestalt check
```

`gestalt check` exits 1 too when a Spec breaks a layout rule, with one line per Problem. A Command that was misused, such as one with a required flag missing, exits 2.

## Hand the Spec to another renderer

A Spec is plain Vega-Lite holding its data and its look, so any Vega-Lite renderer draws it the same way, with no gestalt code. The Python `vl_convert` package, which `gestalt render` uses too, takes a Command's output as it comes:

```python
import subprocess

import vl_convert

made = subprocess.run(
    ["gestalt", "bars", "--x", "Sales index", "--y", "region"],
    input=last_month.to_csv(index=False),
    capture_output=True,
    text=True,
    check=True,
)
svg = vl_convert.vegalite_to_svg(made.stdout)
print(svg[: svg.index(">") + 1])
```

A Form's Spec fills its container, and a renderer with no page around it, such as `vl_convert` here, draws it at Vega-Lite's fallback width of 300px. Give it a width first if you need another, or use `gestalt render`.
