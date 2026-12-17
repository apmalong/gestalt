import altair as alt
import pandas as pd
import vl_convert as vlc

import gestalt


def test_the_theme_removes_non_data_ink() -> None:
    gestalt.use_theme()
    chart = alt.Chart(pd.DataFrame({"x": [1, 2], "y": [3, 4]})).mark_line().encode(x="x", y="y")

    config = chart.to_dict()["config"]

    assert config["view"]["stroke"] is None
    assert config["axis"]["grid"] is False
    assert config["axis"]["ticks"] is False


def test_the_theme_renders_to_svg() -> None:
    gestalt.use_theme()
    chart = alt.Chart(pd.DataFrame({"x": [1, 2], "y": [3, 4]})).mark_line().encode(x="x", y="y")

    assert vlc.vegalite_to_svg(chart.to_dict()).startswith("<svg")
