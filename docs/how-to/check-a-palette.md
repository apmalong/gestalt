# Check a palette of your own

`check()` takes a palette as well as a chart, and holds it to the rules every palette gestalt ships passes ([Color](../explanation/color.md#the-rules-every-palette-passes)).

Make a `Palette` from its name, kind, colors, the background it is for, and its source, then check it:

```python
import gestalt
from gestalt.palettes import Palette

mine = Palette(
    "mine", "categorical", ("#1f77b4", "#ff7f0e", "#2ca02c"), "light", "matplotlib tab10"
)
for problem in gestalt.check(mine):
    print(problem.rule, problem.colors, round(problem.measured, 1), problem.vision)
```

Each `Problem` names its `rule`, the `colors` involved, what it `measured` against the `threshold`, and, for color-blind separation, the simulated `vision`. Here the orange stands at 2.5:1 against white, short of 3:1, and the orange and green come within ΔE 2.5 of each other under protanopia, short of 10. Change those colors and check again until the list is empty.
