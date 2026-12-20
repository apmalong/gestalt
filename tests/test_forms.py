"""What every Form shares: its call shape."""

import inspect

import pandas as pd
import pytest

import gestalt

TABLE = pd.DataFrame({"a": ["x", "y"], "b": [1, 2], "extra": ["p", "q"]})

POSITIONAL = {
    "lines": ("a", "b"),
    "bars": ("b", "a"),
    "dots": ("b", "a"),
    "scatter": ("b", "b"),
    "slope": ("a", "b"),
    "histogram": ("b",),
    "bullet": ("b", "a"),
}
"""Each Form's positional arguments after ``data``: its axes, ``x`` and ``y`` (``x`` alone for a
histogram)."""


def test_the_table_names_every_form() -> None:
    forms = {
        name
        for name in gestalt.__all__
        if inspect.isfunction(export := getattr(gestalt, name))
        and next(iter(inspect.signature(export).parameters), None) == "data"
    }

    assert set(POSITIONAL) == forms


@pytest.mark.parametrize("form", sorted(POSITIONAL))
def test_every_argument_after_the_axes_is_passed_by_name(form: str) -> None:
    with pytest.raises(TypeError, match=r"takes \d+ positional arguments? but \d+ were given"):
        getattr(gestalt, form)(TABLE, *POSITIONAL[form], "extra")
