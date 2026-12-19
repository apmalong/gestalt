"""The documentation site, as MkDocs builds it (spec #91, seam 2)."""

import inspect
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import altair as alt
import pytest

import gestalt
from gestalt.palettes import BACKGROUND_COLORS, Background

ROOT = Path(__file__).parents[1]
WIDTHS = [390, 1280]
SECTIONS = ["Tutorials", "How-to guides", "Reference", "Explanation"]
FORMS = sorted(
    name
    for name in gestalt.__all__
    if inspect.isfunction(export := getattr(gestalt, name))
    and next(iter(inspect.signature(export).parameters), None) == "data"
)
"""Every Form gestalt exports, each a function that takes ``data`` first, so a new Form needs
its reference page and thumbnail."""


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The site, built strictly into a fresh folder."""
    out = tmp_path_factory.mktemp("site")
    subprocess.run(
        [sys.executable, "-m", "mkdocs", "build", "--strict", "--quiet", "-d", str(out)],
        cwd=ROOT,
        check=True,
    )
    return out


def test_the_nav_holds_the_four_diataxis_sections(site: Path) -> None:
    home = (site / "index.html").read_text(encoding="utf-8")
    primary = home[home.index('md-nav--primary"') :]

    label = r'<label class="md-nav__link" for="__nav_\d+"[^>]*>\s*<span[^>]*>\s*([^<]+?)\s*<'
    tops = re.findall(label, primary)

    assert [t for t in tops if t in SECTIONS] == SECTIONS


@pytest.mark.parametrize("form", FORMS)
def test_the_home_page_links_each_forms_thumbnail_on_light_and_dark_to_its_page(
    site: Path, form: str
) -> None:
    home = (site / "index.html").read_text(encoding="utf-8")

    link = re.search(rf'<a href="reference/{form}/">(.*?)</a>', home, re.S)

    assert link, f"no link to the {form} page"
    for background in ("light", "dark"):
        assert f'src="thumbnails/{form}-{background}.png#only-{background}"' in link.group(1)
        assert (site / "thumbnails" / f"{form}-{background}.png").stat().st_size > 0


@pytest.mark.parametrize("name", gestalt.__all__)
def test_every_name_gestalt_exports_has_a_reference_entry(site: Path, name: str) -> None:
    pages = "".join(
        page.read_text(encoding="utf-8") for page in (site / "reference").glob("*/index.html")
    )

    assert re.search(rf'id="gestalt\.\w+\.{name}"', pages), f"{name} has no reference entry"


def charts(page: str) -> list[dict[Background, dict[str, Any]]]:
    """Each chart on a page: its Vega-Lite spec for each background."""
    found = []
    for block in re.findall(r'<div class="gestalt-chart">(.*?)</div>\s*</div>', page, re.S):
        specs = re.findall(
            r'<script type="application/json" data-background="(\w+)">(.*?)</script>', block, re.S
        )
        found.append({background: json.loads(spec) for background, spec in specs})
    return found


def chart_of(spec: dict[str, Any]) -> alt.TopLevelMixin:
    """An Altair chart from its spec, of the class its top level names."""
    kinds: dict[str, Any] = {
        "layer": alt.LayerChart,
        "vconcat": alt.VConcatChart,
        "hconcat": alt.HConcatChart,
        "facet": alt.FacetChart,
    }
    kind = next((kinds[key] for key in kinds if key in spec), alt.Chart)
    chart: alt.TopLevelMixin = kind.from_dict(spec, validate=False)
    return chart


@pytest.mark.parametrize("form", FORMS)
def test_each_form_has_a_reference_page_with_its_signature_and_a_chart_passing_on_both(
    site: Path, form: str
) -> None:
    page = (site / "reference" / form / "index.html").read_text(encoding="utf-8")

    found = charts(page)

    assert 'class="doc-signature' in page, f"no signature on the {form} page"
    assert found, f"no chart on the {form} page"
    for specs in found:
        assert set(specs) == {"light", "dark"}
        for background, spec in specs.items():
            assert spec["config"]["background"] == BACKGROUND_COLORS[background]
            assert gestalt.check(chart_of(spec), widths=WIDTHS) == []
