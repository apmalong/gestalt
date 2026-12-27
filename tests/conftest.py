from collections.abc import Iterator

import altair as alt
import pytest

import gestalt


@pytest.fixture(autouse=True)
def _restore_the_altair_theme() -> Iterator[None]:
    """Tests enable gestalt themes globally; put the default back so no test sees another's."""
    yield
    alt.theme.enable("default")


@pytest.fixture(params=[False, True], ids=["light", "dark"])
def dark(request: pytest.FixtureRequest) -> Iterator[bool]:
    """Whether gestalt's dark theme is on: the test runs once on each background."""
    gestalt.use_theme(dark=request.param)
    yield request.param
    gestalt.use_theme()
