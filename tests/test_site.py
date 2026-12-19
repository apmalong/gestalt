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
from gestalt.form import WIDTHS as FORM_WIDTHS
from gestalt.palettes import BACKGROUND_COLORS, Background

ROOT = Path(__file__).parents[1]
WIDTHS = list(FORM_WIDTHS)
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


def test_the_nav_holds_the_four_diataxis_sections_each_named_once(site: Path) -> None:
    home = (site / "index.html").read_text(encoding="utf-8")
    primary = home[home.index('md-nav--primary"') :]

    named = re.findall(r'<span class="md-ellipsis">\s*([^<]+?)\s*<', primary)
    tops = re.findall(
        r'md-nav__item--section[^"]*">.*?<span class="md-ellipsis">\s*([^<]+?)\s*<', primary, re.S
    )

    assert [t for t in tops if t in SECTIONS] == SECTIONS
    assert {section: named.count(section) for section in SECTIONS} == dict.fromkeys(SECTIONS, 1)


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
    """Each chart on a page: its Vega-Lite spec for each background it is drawn on."""
    return [specs for specs, _ in marked_charts(page)]


def marked_charts(page: str) -> list[tuple[dict[Background, dict[str, Any]], bool]]:
    """Each chart on a page, with its spec for each background it is drawn on, and whether it
    fails ``check()`` on purpose."""
    found = []
    chart = (
        r'<div class="gestalt-chart"([^>]*)><div class="vis"></div>'
        r"((?:<script[^>]*>.*?</script>)*)</div>"
    )
    for marks, block in re.findall(chart, page, re.S):
        specs = re.findall(
            r'<script type="application/json" data-background="(\w+)">(.*?)</script>', block, re.S
        )
        drawn = {background: json.loads(spec.replace("<\\/", "</")) for background, spec in specs}
        found.append((drawn, 'data-fails="on purpose"' in marks))
    return found


def test_every_chart_on_the_site_passes_check_but_those_that_fail_on_purpose(site: Path) -> None:
    wrong, failing = {}, set()
    for page in sorted(site.glob("**/index.html")):
        for i, (drawn, fails) in enumerate(marked_charts(page.read_text(encoding="utf-8"))):
            if fails:
                failing.add(page.parent.relative_to(site).as_posix())
            passes = {
                background: gestalt.check(chart_of(spec), widths=WIDTHS) == []
                for background, spec in drawn.items()
            }
            if (not all(passes.values())) != fails:
                wrong[f"{page.parent.relative_to(site)} #{i}"] = passes

    assert wrong == {}
    assert failing == {"explanation/layout-check", "tutorials/first-chart", "how-to/check-a-chart"}


OLD_SECTIONS = {
    "one-line", "color-blind",
    "lines", "highlight", "small-multiples", "bars", "dots", "scatter", "slope", "histogram",
    "bullet",
    "palettes", "kinds",
    "labels", "legend", "panels",
}  # fmt: skip
"""The sections of the single-page gallery the site replaced, which old links point at."""


def test_every_old_gallery_section_moves_to_a_page_that_exists(site: Path) -> None:
    script = (ROOT / "docs" / "javascripts" / "old-links.js").read_text(encoding="utf-8")
    moved = dict(re.findall(r'^\s+"?([\w-]+)"?: "([\w/-]+)",$', script, re.M))

    assert set(moved) == OLD_SECTIONS
    assert [page for page in moved.values() if not (site / page / "index.html").exists()] == []
    gallery = (site / "gallery" / "index.html").read_text(encoding="utf-8")
    assert 'location.replace("../" + location.hash)' in gallery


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
