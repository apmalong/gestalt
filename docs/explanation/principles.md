# Principles

Every default gestalt sets serves one of these principles.

- **Show the data** (Tufte). Spend ink on data and remove what does not carry information: chart frames, heavy gridlines, tick marks, decoration.
- **Make comparisons easy** (Few, Cleveland & McGill). Use position on a common scale wherever you can. Prefer it to length, angle, area and color, in that order.
- **Use preattentive attributes on purpose** (Ware). Color, size and contrast pull the eye before anything is read, so use them only for meaning. Draw context in gray and give the data that matters a strong color.
- **Label directly.** Put a label next to its line instead of sending the reader to a legend.
- **Small multiples beat busy charts** (Tufte). Draw the same chart once per group, on shared scales.

## One line of code changes the whole chart

The same Altair chart under Altair's default theme and after `gestalt.use_theme()`. The frame, gridlines and tick marks go; the axes drop to a quiet gray; the five regions take color-blind-safe colors. Both pass `check()`, which measures the layout: the theme changes how the chart looks, not where things sit.

<!-- figure: before-and-after -->
