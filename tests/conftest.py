from collections.abc import Iterator

import altair as alt
import pytest


@pytest.fixture(autouse=True)
def _restore_the_altair_theme() -> Iterator[None]:
    """Tests enable gestalt themes globally; put the default back so no test sees another's."""
    yield
    alt.theme.enable("default")
