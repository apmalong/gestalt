"""Derive the diverging ramp for the dark background from ColorBrewer RdBu (ADR 0001).

No published diverging ramp has a dark middle, so gestalt derives one. Each arm keeps the hue and
chroma of RdBu's most saturated stop on that side (#b2182b red, #2166ac blue). Lightness climbs in
equal CIELAB L* steps from a neutral middle just above the background (L* 20) to the ends (L* 75),
and chroma climbs from zero with it. Colors outside sRGB keep their lightness and hue and lose
chroma until they fit.

The middle sits about 9 L* above the dark background (#1e1e1e, L* 11): close enough to read as
"neutral", far enough to stay visible. The ends stop at L* 75 rather than near white so that the
brightest stops do not glare on a dark background, while five steps a side stay about 11 L* apart.

Run it to print the stops that `gestalt.palettes.diverging(dark=True)` stores:

    python scripts/derive_dark_diverging.py
"""

from coloraide import Color

from gestalt.palettes import diverging

MIDDLE_LIGHTNESS = 20.0
END_LIGHTNESS = 75.0
STOPS = 11
# The most saturated stop of each RdBu arm: its second and second-to-last stops. The outermost stops
# share their hues but have far less chroma (34-45 against 44-68), which made a dusty ramp.
RED_ARM_STOP, BLUE_ARM_STOP = 1, -2


def derive() -> tuple[str, ...]:
    """Return the dark diverging ramp's stops as hex colors, red end first."""
    rdbu = diverging().colors
    red, blue = (Color(rdbu[i]).convert("lch") for i in (RED_ARM_STOP, BLUE_ARM_STOP))
    middle_index = STOPS // 2
    stops = []
    for i in range(STOPS):
        steps_out = abs(i - middle_index)
        arm = red if i < middle_index else blue
        lightness = MIDDLE_LIGHTNESS + steps_out * (END_LIGHTNESS - MIDDLE_LIGHTNESS) / middle_index
        chroma = arm["chroma"] * steps_out / middle_index
        hue = arm["hue"] if steps_out else 0.0
        color = Color("lch", [lightness, chroma, hue]).fit("srgb", method="lch-chroma")
        stops.append(color.convert("srgb").to_string(hex=True))
    return tuple(stops)


if __name__ == "__main__":
    print("\n".join(derive()))
