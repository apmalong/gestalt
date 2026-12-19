import importlib.util
import json
import re
import warnings
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest

import gestalt

GALLERY_SCRIPT = Path(__file__).parents[1] / "scripts" / "build_gallery.py"

# The sidebar's parts, and their sections, in order (spec #76, Q4).
CONTENTS = {
    "Start": ["One line of code changes the whole chart", "What color-blind readers see"],
    "Forms": [
        "Lines",
        "Highlight",
        "Small multiples",
        "Bars",
        "Dots",
        "Scatter plots",
        "Slopegraphs",
        "Histograms",
        "Bullet graphs",
    ],
    "Color": ["Every palette, on its own background", "Each kind of color, light and dark"],
    "Layout check": [
        "Labels that collide",
        "A legend in the order of the lines",
        "Panels that run together",
    ],
}


class Page(HTMLParser):
    """The sidebar's groups and links, the sections' anchors and titles, and the charts."""

    def __init__(self) -> None:
        super().__init__()
        self.groups: list[tuple[str, list[tuple[str, str]]]] = []
        self.sections: dict[str, str] = {}
        self.charts: list[dict[str, str]] = []
        self._in: str | None = None
        self._href = ""
        self._section = ""
        self._current = ""
        self._code = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = {k: v or "" for k, v in attrs}
        if tag == "nav":
            self._in = "nav"
        elif self._in == "nav" and tag == "h4":
            self._in = "nav-group"
        elif self._in == "nav" and tag == "a" and self.groups:  # a link under a group
            self._in, self._href = "nav-link", found.get("href", "")
        elif tag == "section" and "id" in found:
            self._section = self._current = found["id"]
        elif tag == "h2" and self._section:
            self._in = "title"
        elif "data-light" in found or "data-spec" in found:
            self.charts.append(found | {"section": self._current})
        elif tag == "pre" and "code" in found.get("class", "").split():
            self._code = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "pre":
            self._code = False
        elif tag == "nav":
            self._in = None
        elif tag in ("h4", "a") and self._in in ("nav-group", "nav-link"):
            self._in = "nav"
        elif tag == "h2" and self._in == "title":
            self._in, self._section = None, ""

    def handle_data(self, data: str) -> None:
        if self._code:  # the code shown under the chart before it, as written
            self.charts[-1]["code"] = self.charts[-1].get("code", "") + data
            return
        text = data.strip()
        if not text:
            return
        if self._in == "nav-group":
            self.groups.append((text, []))
        elif self._in == "nav-link":
            self.groups[-1][1].append((text, self._href))
        elif self._in == "title":
            self.sections[self._section] = self.sections.get(self._section, "") + text


def background(chart: dict[str, Any]) -> str:
    """The background a spec draws on: its own, else the Vega theme it embeds with (Altair's
    "dark"), else Vega's white."""
    own = chart.get("config", {}).get("background")
    theme = chart.get("usermeta", {}).get("embedOptions", {}).get("theme")
    return str(own or theme or "white")


@pytest.fixture(scope="module")
def gallery() -> Any:
    spec = importlib.util.spec_from_file_location("build_gallery", GALLERY_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def built(gallery: Any) -> tuple[Page, dict[str, Any]]:
    page_html: str = gallery.build()
    page = Page()
    page.feed(page_html)
    found = re.search(r"const specs = (\{.*?\});\n", page_html, re.S)
    assert found is not None
    specs: dict[str, Any] = json.loads(found.group(1).replace("<\\/", "</"))
    return page, specs


def test_the_sidebar_lists_every_section_once_under_its_group_in_order(
    built: tuple[Page, dict[str, Any]],
) -> None:
    page, _ = built

    assert [(group, [name for name, _ in links]) for group, links in page.groups] == list(
        CONTENTS.items()
    )
    links = [href for _, group_links in page.groups for _, href in group_links]
    assert all(href.startswith("#") for href in links)
    assert sorted(href[1:] for href in links) == sorted(page.sections)  # each section, once
    titles = {f"#{anchor}": title for anchor, title in page.sections.items()}
    assert all(
        titles[href] == name or titles[href].startswith(f"{name}:")
        for _, group_links in page.groups
        for name, href in group_links
    )


def test_every_chart_carries_its_light_and_its_dark_version_but_the_side_by_side_kinds(
    built: tuple[Page, dict[str, Any]],
) -> None:
    page, specs = built

    toggled = [chart for chart in page.charts if "data-light" in chart]
    assert {chart["section"] for chart in page.charts if chart not in toggled} == {"kinds"}
    for chart in toggled:
        light, dark = specs[chart["data-light"]], specs[chart["data-dark"]]
        assert background(light) != background(dark)


def test_each_form_example_shows_the_line_of_code_that_draws_it(
    gallery: Any, built: tuple[Page, dict[str, Any]]
) -> None:
    page, specs = built
    data = {name: make() for name, make in gallery.DATA.items()}
    forms = {href[1:] for part, links in page.groups if part == "Forms" for _, href in links}

    examples = [chart for chart in page.charts if chart["section"] in forms]
    assert examples and all("code" in chart for chart in examples)
    assert not [chart for chart in page.charts if chart["section"] not in forms and "code" in chart]
    for chart in examples:
        for key, theme in (
            (chart["data-light"], gestalt.THEME_NAME),
            (chart["data-dark"], gestalt.DARK_THEME_NAME),
        ):

            def shown(code: str = chart["code"]) -> Any:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", gestalt.FallbackWarning)
                    # The line as printed, run here rather than by the gallery's own runner.
                    return eval(code, {"gestalt": gestalt, **data})

            assert gallery.spec(shown, theme) == specs[key], chart["code"]
