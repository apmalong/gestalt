# Command line

The `gestalt` command line gives each Form a Command that reads a table and writes the chart's Spec, plus `gestalt check`, `gestalt dashboard` and `gestalt render`. A Spec is one line of Vega-Lite JSON that carries its data and its look. Each Command reads stdin (a Form Command or `gestalt dashboard` can read files instead) and writes stdout, so Commands join with pipes. [Build a chart in a pipeline](../how-to/pipeline.md) shows them together.

Every Command exits with:

- **0** when it did its job: a Form Command drew its chart (a `FallbackWarning` or `BankingWarning` still goes to stderr), `gestalt check` passed the Spec, `gestalt dashboard` wrote the Dashboard's Spec, or `gestalt render` wrote the file.
- **1** when gestalt refused, or `gestalt check` found Problems. The message on stderr is the one the Python API gives.
- **2** when the Command was misused, such as a missing flag, an unknown format or a file that cannot be read.

A Command reads only its arguments and stdin, and never uses the network. The same input gives the same output on one machine. The exception is `gestalt render pdf`, which draws the same each time even though its bytes differ.

Each section below is the Command's own `--help`.

<!-- commands -->
