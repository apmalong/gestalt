# Color

gestalt uses color for meaning only, and checks every palette it ships before it ships it ([ADR 0001](../adr/0001-palettes-must-pass-contrast-and-color-blind-checks.md)).

**ΔE** (delta E) measures how different two colors look to a person: their distance in a color space built so that equal distances look like equal differences. gestalt uses **ΔE2000** (CIEDE2000), the current formula. A ΔE of about 1 is the smallest difference most people can see side by side; 10 or more is clearly different at a glance.

## The rules every palette passes

`check()` holds every palette gestalt ships to these rules before it ships ([ADR 0001](../adr/0001-palettes-must-pass-contrast-and-color-blind-checks.md)), and any palette of your own to the same ([Check a palette of your own](../how-to/check-a-palette.md)):

- **Contrast** (categorical): each color stands at least 3:1 against its background (WCAG 2.1). gestalt's tests hold the Context gray and the Highlight to the same.
- **Color-blind separation:** every pair of a categorical palette's colors, and a diverging ramp's two ends, stay at least ΔE 10 apart (`MIN_SEPARATION`) under simulated protanopia, deuteranopia and tritanopia, so color-blind readers can still tell them apart.
- **Lightness order** (ramps): each stop sits farther in lightness from the background than the one before; a diverging ramp does so on both sides of its middle.
- **Arm balance** (diverging): the two arms of a diverging ramp match in lightness within 5 L\*, so neither side looks heavier.

## What color-blind readers see

Each categorical palette with normal vision and under the three simulated color-vision deficiencies, with its closest pair. Altair's default has pairs that become nearly the same color; gestalt's stay apart.

<!-- figure: color-blind -->

## Every palette, on its own background

What `gestalt.check()` says about each palette gestalt ships, and about Vega's default for comparison. A palette is checked on the background it is made for.

<!-- figure: palettes -->

Context gray (`#8c8c8c`) draws everything not in Focus, on either background, and the Highlight draws the data in Focus. When a chart has more series than its palette has colors, a Form draws small multiples, or the series in Focus in color and the rest in Context gray, rather than reuse a color.

Each palette comes from a function in `gestalt.palettes`; pass `dark=True` for the one made for the dark background. `palettes.CONTEXT_GRAY` and `palettes.highlight()` give the two Focus colors.

| In code | Kind | Source | License |
|---|---|---|---|
| `categorical()` | categorical | Okabe & Ito (2008): blue, vermillion, green, purple, black on light; orange, sky blue, green, yellow, vermillion, blue on dark | none needed: published color values |
| `sequential()` | sequential | viridis (van der Walt & Smith, 2015), 9 stops: yellow to purple on light, purple to yellow on dark | CC0 |
| `diverging()` | diverging | ColorBrewer RdBu (Brewer, Hatchard & Harrower, 2003), 11 stops; on dark, derived from it by `scripts/derive_dark_diverging.py`: a gray middle, red and blue arms brightening outward | Apache-2.0 (`THIRD_PARTY_NOTICES.md`) |
| `bands()` | sequential | grays for the bullet graph's bands after Few (2006), 5 stops in equal L\* steps | none needed: gestalt's own values |

## Each kind of color, light and dark

Each job color does takes its own kind of palette: categorical colors tell series apart, a sequential ramp orders magnitudes from the background outward, a diverging ramp has a neutral middle with matched arms, and ordered categories sample the sequential ramp evenly. The same chart under `use_theme()` and `use_theme(dark=True)`, side by side whichever background the site shows.

<!-- figure: kinds -->
