::: gestalt.errors.GestaltError
    options:
      heading_level: 1
      show_root_full_path: false

Every refusal raises it: from a Form, `dashboard()` or a `Palette`. It is a `ValueError`, so `except ValueError` catches it too; catch `GestaltError` to tell a refusal from another library's error.

## Example

`lines` draws one row per point, and `sales` with its rows given twice has two:

```python
import pandas as pd

try:
    gestalt.lines(pd.concat([sales, sales]), x="month", y="Sales index", series="region")
except gestalt.GestaltError as refusal:
    print(refusal)
```

[Read a refusal or a FallbackWarning](../how-to/refusals.md) lists what a Form refuses and how to fix it.
