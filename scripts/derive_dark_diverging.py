"""Derive the diverging ramp for the dark background from ColorBrewer RdBu (ADR 0001).

No published diverging ramp has a dark middle, so gestalt derives one. Each arm keeps the hue and
chroma of RdBu's most saturated stop on that side (#b2182b red, #2166ac blue). Lightness climbs in
equal CIELAB L* steps from a neutral middle just above the background (L* 20) to the ends (L* 75),
and chroma climbs from zero with it. Colors outside sRGB keep their lightness and hue and lose
chroma until they fit.

Run it to print the stops that `gestalt.palettes.diverging(dark=True)` stores:

    python scripts/derive_dark_diverging.py
"""

from coloraide import Color

from gestalt.palettes import diverging

MIDDLE_LIGHTNESS = 20.0
END_LIGHTNESS = 75.0
STOPS = 11


def derive() -> tuple[str, ...]:
    """Return the dark diverging ramp's stops as hex colors, red end first."""
    rdbu = diverging().colors
    red, blue = (Color(c).convert("lch") for c in (rdbu[1], rdbu[-2]))
    middle = STOPS // 2
    stops = []
    for i in range(STOPS):
        k = abs(i - middle)  # steps away from the middle
        arm = red if i < middle else blue
        lightness = MIDDLE_LIGHTNESS + k * (END_LIGHTNESS - MIDDLE_LIGHTNESS) / middle
        chroma = arm["chroma"] * k / middle
        hue = arm["hue"] if k else 0.0
        color = Color("lch", [lightness, chroma, hue]).fit("srgb", method="lch-chroma")
        stops.append(color.convert("srgb").to_string(hex=True))
    return tuple(stops)


if __name__ == "__main__":
    print("\n".join(derive()))
