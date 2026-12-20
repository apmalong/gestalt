"""The documentation site, as MkDocs builds it (spec #91, seam 2)."""

import base64
import html
import inspect
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import altair as alt
import pytest
from markdown_exec import ExecutionError

import gestalt
from gestalt.form import WIDTHS as FORM_WIDTHS
from gestalt.palettes import BACKGROUND_COLORS, Background

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import docs_hooks  # noqa: E402
from docs_hooks import GESTALT, HELP_COLUMNS  # noqa: E402

pytestmark = pytest.mark.xdist_group("site")
"""Every test here reads one site, built once by the module's fixture: run in parallel, they share
one worker, or each worker would build the site again."""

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


COMMANDS = ["", *FORMS, "check", "render"]
"""``gestalt`` itself, then each of its Commands."""


def page_text(page: Path) -> str:
    """What a built page reads as: its HTML without tags, entities turned back to characters."""
    return html.unescape(re.sub(r"<[^>]+>", "", page.read_text(encoding="utf-8")))


@pytest.mark.parametrize("command", COMMANDS, ids=lambda command: command or "gestalt")
def test_the_command_line_reference_holds_each_commands_help(site: Path, command: str) -> None:
    helped = subprocess.run(
        [str(GESTALT / "gestalt"), *([command] if command else []), "--help"],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "COLUMNS": str(HELP_COLUMNS)},
    )

    page = page_text(site / "reference" / "cli" / "index.html")

    assert helped.stdout.replace("\r\n", "\n").strip() in page


def test_the_pipeline_how_to_shows_the_svg_its_pipeline_renders(site: Path) -> None:
    page = (site / "how-to" / "pipeline" / "index.html").read_text(encoding="utf-8")

    shown = re.findall(r'<img [^>]*src="data:image/svg\+xml;base64,([^"]+)"', page)

    assert shown, "no rendered chart on the pipeline page"
    svg = base64.b64decode(shown[0]).decode()
    assert svg.startswith("<svg") and ' width="640"' in svg.split(">", 1)[0]


def test_a_pipeline_that_fails_fails_the_build() -> None:
    with pytest.raises(ExecutionError, match="exit 2"):
        docs_hooks.run_pipeline("gestalt lines --x month < sales.csv")
