# Palettes must pass contrast and color-blind checks, even when that trims a published palette

Every palette gestalt ships passes its own `check()`. Categorical colors, the context gray and the
highlight need a WCAG contrast ratio of at least 3:1 against their background. Every pair of
categorical colors needs CIEDE2000 ΔE of at least 10 under simulated protanopia and deuteranopia
(Machado 2009) and tritanopia (Brettel 1997) at full severity. Ramps instead keep a strict
lightness (CIELAB L\*) order measured from the background, because lightness survives every kind of
color blindness: a sequential ramp moves away from the background stop by stop, and a diverging ramp
does so on both sides of its middle stop. A diverging ramp also needs arm balance (mirrored stops
within 5 L\* of each other) and two ends that pass color-blind separation.

We keep published palettes rather than adjusting their colors, so the rules trim them: on white the
categorical palette is the five Okabe–Ito colors that reach 3:1 (orange, sky blue and yellow fall
to 1.3–2.3), and on dark (`#1e1e1e`) it is six (black fails contrast, and purple sits ΔE 7.9 from
orange under tritanopia). Vega's default Tableau10 fails both rules (ΔE 1.2 under deuteranopia).

## Considered options

- **Darken or lighten the failing colors to pass.** Rejected: darkened yellow and orange drift
  toward brown and vermillion and weaken the color-blind separation Okabe–Ito was designed for.
- **Report contrast as a warning only.** Rejected: a principled default that fails its own rule is
  no default.
- **A ΔE threshold of 7.5,** which keeps seven colors on dark. Rejected for the clearer bar of 10.

## Consequences

- Few categories get distinct colors (five on white). Charts with more should highlight one series
  and draw the rest in context gray, not cycle colors.
- No published diverging ramp has a dark midpoint, so the dark diverging ramp is derived from the
  ColorBrewer RdBu red and blue (the hue and chroma of each arm's most saturated stop) and must pass
  the same ramp checks. It is one of two ramps gestalt designs itself.
- The bands behind a bullet graph are the other: five grays in equal CIELAB L* steps outward
  from each background, after Few's bullet graph specification. The farthest stays at least 3:1
  against the theme's ink, so the measure and target stay readable over it. They pass the same
  ramp checks.
