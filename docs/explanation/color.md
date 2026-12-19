# Color

gestalt uses color for meaning only, and checks every palette it ships before it ships it ([ADR 0001](../adr/0001-palettes-must-pass-contrast-and-color-blind-checks.md)).

**ΔE** (delta E) measures how different two colors look to a person: their distance in a color space built so that equal distances look like equal differences. gestalt uses **ΔE2000** (CIEDE2000), the current formula. A ΔE of about 1 is the smallest difference most people can see side by side; 10 or more is clearly different at a glance. `check()` holds every pair of a categorical palette's colors at least 10 apart (`MIN_SEPARATION`) under simulated protanopia, deuteranopia and tritanopia, so color-blind readers can still tell its series apart.

## What color-blind readers see

Each categorical palette with normal vision and under the three simulated color-vision deficiencies, with its closest pair. Altair's default has pairs that become nearly the same color; gestalt's stay apart.

<!-- figure: color-blind -->

## Every palette, on its own background

What `gestalt.check()` says about each palette gestalt ships, and about Vega's default for comparison. A palette is checked on the background it is made for: categorical colors, the Context gray and the Highlight need a contrast of at least 3:1 against it (WCAG 2.1).

<!-- figure: palettes -->

## Each kind of color, light and dark

Each job color does takes its own kind of palette: categorical colors tell series apart, a sequential ramp orders magnitudes from the background outward, a diverging ramp has a neutral middle with matched arms, and ordered categories sample the sequential ramp evenly. The same chart under `use_theme()` and `use_theme(dark=True)`, side by side whichever background the site shows.

<!-- figure: kinds -->
