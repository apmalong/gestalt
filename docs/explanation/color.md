# Color

gestalt uses color for meaning only, and checks every palette it ships before it ships it ([ADR 0001](../adr/0001-palettes-must-pass-contrast-and-color-blind-checks.md)).

**ΔE** (delta E) measures how different two colors look to a person: their distance in a color space built so that equal distances look like equal differences. gestalt uses **ΔE2000** (CIEDE2000), the current formula. A ΔE of about 1 is the smallest difference most people can see side by side; 10 or more is clearly different at a glance. `check()` holds every pair of a categorical palette's colors at least 10 apart (`MIN_SEPARATION`) under simulated protanopia, deuteranopia and tritanopia, so color-blind readers can still tell its series apart.

## The rules every palette passes

`check()` holds every palette gestalt ships to these rules before it ships ([ADR 0001](../adr/0001-palettes-must-pass-contrast-and-color-blind-checks.md)), and any palette of your own to the same ([Check a palette of your own](../how-to/check-a-palette.md)):

- **Contrast** (categorical): each color stands at least 3:1 against its background (WCAG 2.1).
- **Color-blind separation** (categorical): every pair of colors stays at least ΔE 10 apart under simulated protanopia, deuteranopia and tritanopia.
- **Lightness order** (ramps): each stop sits farther in lightness from the background than the one before. A diverging ramp does so on both sides of its middle, with its two arms matched within 5 L\*, and its two ends stay apart under color blindness.

## What color-blind readers see

Each categorical palette with normal vision and under the three simulated color-vision deficiencies, with its closest pair. Altair's default has pairs that become nearly the same color; gestalt's stay apart.

<!-- figure: color-blind -->

## Every palette, on its own background

What `gestalt.check()` says about each palette gestalt ships, and about Vega's default for comparison. A palette is checked on the background it is made for: categorical colors, the Context gray and the Highlight need a contrast of at least 3:1 against it (WCAG 2.1).

<!-- figure: palettes -->

Context gray (`#8c8c8c`) draws everything not in Focus, on either background, and the Highlight draws the data in Focus. When a chart has more series than its palette has colors, a Form draws small multiples, or the series in Focus in color and the rest in Context gray, rather than reuse a color.

| Palette | Source | License |
|---|---|---|
| okabe-ito, light and dark | Okabe & Ito (2008), *Color Universal Design* | none needed: published color values |
| viridis, light and dark | van der Walt & Smith (2015), viridis for matplotlib | CC0 |
| rdbu-light | Brewer, Hatchard & Harrower (2003), ColorBrewer RdBu | Apache-2.0 (`THIRD_PARTY_NOTICES.md`) |
| rdbu-dark | derived from ColorBrewer RdBu by `scripts/derive_dark_diverging.py`: a gray middle, red and blue arms brightening outward | Apache-2.0 (`THIRD_PARTY_NOTICES.md`) |
| bands, light and dark | grays for the bullet graph's bands after Few (2006), in equal L\* steps | none needed: gestalt's own values |

## Each kind of color, light and dark

Each job color does takes its own kind of palette: categorical colors tell series apart, a sequential ramp orders magnitudes from the background outward, a diverging ramp has a neutral middle with matched arms, and ordered categories sample the sequential ramp evenly. The same chart under `use_theme()` and `use_theme(dark=True)`, side by side whichever background the site shows.

<!-- figure: kinds -->
