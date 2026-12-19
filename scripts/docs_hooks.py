"""MkDocs hooks for gestalt's documentation site (spec #91), named in ``mkdocs.yml``.

Every ``python`` block on the site runs at build time through markdown-exec, its code shown
above what it gives: what it prints, and, when its last line is a chart, the chart, live. Each
page runs its blocks in order, in two sessions: one under the light theme and one under the dark,
so each chart is drawn for both backgrounds and the site's toggle swaps them.
A block that raises fails the strict build.

The hooks also write the stylesheet that gives the site gestalt's own colors, the Glossary page
from ``GLOSSARY.md``, a thumbnail of each Form for the home page's grid, and, until it is retired
(#94), the single-page gallery at ``gallery/``.
"""

import ast
import html
import json
import re
import sys
import warnings
from collections.abc import Callable, Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Any
from unittest.mock import patch
from weakref import WeakKeyDictionary

import altair as alt
import vl_convert as vlc
from markdown import Markdown
from markdown_exec import ExecutionError, base_format
from markupsafe import Markup
from mkdocs.config.defaults import MkDocsConfig
from mkdocs.structure.files import File, Files
from mkdocs.structure.pages import Page

import gestalt
from gestalt import layout
from gestalt.palettes import BACKGROUND_COLORS, Background, highlight
from gestalt.theme import INK, SPACING

sys.path.insert(0, str(Path(__file__).parent))
import build_gallery  # noqa: E402

THEMES: dict[Background, str] = {"light": gestalt.THEME_NAME, "dark": gestalt.DARK_THEME_NAME}
"""The Altair theme each session runs under, by the background it draws on."""

Sessions = dict[Background, dict[str, Any]]
"""A page's two sessions: the globals its blocks have built so far, by background."""

_sessions: "WeakKeyDictionary[Markdown, Sessions]" = WeakKeyDictionary()

ROOT = Path(__file__).parents[1]

FORMS: dict[str, str] = {
    "lines": "change over time",
    "bars": "magnitudes, from zero",
    "dots": "values on one scale",
    "scatter": "two quantities",
    "slope": "change between two points",
    "histogram": "how values spread",
    "bullet": "a measure against its target",
}
"""Each Form on the home page's grid, and what it shows. Its thumbnail is the chart the first
example on its reference page draws."""
THUMBNAIL_WIDTH = 360
"""A thumbnail's width in px, drawn at twice that for sharp screens: about the width of a card in
Material's grid, which holds two across on a desktop. gestalt's own."""
FORMS_GRID = "<!-- forms -->"
"""Where the home page takes its grid of Forms."""


def on_config(config: MkDocsConfig) -> MkDocsConfig:
    """Run every ``python`` block through ``run_block``."""
    fences = config.mdx_configs.setdefault("pymdownx.superfences", {})
    fences.setdefault("custom_fences", []).append(
        {"name": "python", "class": "python", "format": python_fence}
    )
    return config


def on_files(files: Files, config: MkDocsConfig) -> Files:
    """Add the generated stylesheet, the Glossary page, the Forms' thumbnails and the single-page
    gallery to the site."""
    files.append(File.generated(config, "stylesheets/gestalt.css", content=stylesheet()))
    files.append(File.generated(config, "reference/glossary.md", content=glossary()))
    for form in FORMS:
        code = first_example(Path(config.docs_dir) / "reference" / f"{form}.md")
        for background in THEMES:
            png = thumbnail(code, background)
            files.append(File.generated(config, f"thumbnails/{form}-{background}.png", content=png))
    files.append(File.generated(config, "gallery/index.html", content=build_gallery.build()))
    return files


def on_page_markdown(markdown: str, page: Page, **_: Any) -> str:
    """Put the grid of Forms where the home page asks for it."""
    return markdown.replace(FORMS_GRID, forms_grid()) if page.is_homepage else markdown


def forms_grid() -> str:
    """A card per Form: its thumbnail on the background the site shows, its name and what it
    shows, each linking to its reference page."""
    cards = "".join(
        f"- [![{form}](thumbnails/{form}-light.png#only-light)"
        f"![{form}](thumbnails/{form}-dark.png#only-dark)](reference/{form}.md)\n"
        f"  **[{form}](reference/{form}.md)**: {shows}\n"
        for form, shows in FORMS.items()
    )
    return f'<div class="grid cards" markdown>\n\n{cards}\n</div>'


def glossary() -> str:
    """The Glossary page: ``GLOSSARY.md`` under the heading Glossary in place of its own title."""
    text = (ROOT / "GLOSSARY.md").read_text(encoding="utf-8")
    page, titles = re.subn(r"\A# .*\n", "# Glossary\n", text)
    if titles != 1:
        raise ValueError(
            "GLOSSARY.md must start with a '# ' title for the Glossary page to replace."
        )
    return page


def first_example(page: Path) -> str:
    """The code of the first ``python`` block on a reference page."""
    found = re.search(r"^```python\n(.*?)^```", page.read_text(encoding="utf-8"), re.S | re.M)
    if found is None:
        raise ValueError(f"{page.name} has no python example to draw its Form's thumbnail from.")
    return found.group(1)


def thumbnail(code: str, background: Background) -> bytes:
    """The chart ``code`` draws on ``background``, as a PNG ``THUMBNAIL_WIDTH`` px wide."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", gestalt.FallbackWarning)
        chart = _run_on(code, _starting_globals(), background)
    spec = layout.at_width(_spec(chart, background), THUMBNAIL_WIDTH)
    png: bytes = vlc.vegalite_to_png(spec, scale=2)
    return png


def python_fence(
    source: str, language: str, class_name: str, options: dict[str, Any], md: Markdown, **_: Any
) -> Markup:
    """A ``python`` block: its code, then what running it gives. The code is shown as a ``py``
    block, which highlights the same, since a ``python`` block would come back here and run
    again."""
    sessions = _sessions.setdefault(md, {background: _starting_globals() for background in THEMES})

    def run(code: str, **__: Any) -> str:
        return run_block(code, sessions)

    rendered: Markup = base_format(
        language="py", run=run, code=source, md=md, html=True, source="above"
    )
    return rendered


def _starting_globals() -> dict[str, Any]:
    """What every page's blocks start with: ``gestalt``, and the example data by name."""
    return {"gestalt": gestalt, **build_gallery.frames()}


def run_block(code: str, sessions: Sessions) -> str:
    """Run ``code`` in each background's session and return what it gives, as HTML: what it
    printed and the warnings it raised (in the light session), then its last line's chart, if it
    is one."""
    printed, results = "", {}
    for background, scope in sessions.items():
        out: list[str] = []

        def print_into_out(*args: Any, out: list[str] = out, **_: Any) -> None:
            out.append(" ".join(map(str, args)))

        scope["print"] = print_into_out
        try:
            with warnings.catch_warnings(record=True) as raised:
                warnings.simplefilter("always")
                results[background] = _run_on(code, scope, background)
        except Exception as error:
            raise ExecutionError(f"{type(error).__name__}: {error}") from error
        out.extend(f"{w.category.__name__}: {w.message}" for w in raised)
        if background == "light":
            printed = "\n".join(out)
    shown = f'<pre class="output"><code>{html.escape(printed)}</code></pre>' if printed else ""
    if all(isinstance(result, alt.TopLevelMixin) for result in results.values()):
        shown += chart_html(results)
    return shown


def _run_on(code: str, scope: dict[str, Any], background: Background) -> Any:
    """Run ``code`` in ``scope`` under the background's theme and return its last line's value."""
    with _theme(background):
        return _execute(code, scope)


def _spec(chart: Any, background: Background) -> dict[str, Any]:
    """The Vega-Lite spec of a chart built under the background's theme, sized to its container."""
    spec: dict[str, Any] = build_gallery.spec(_made(chart), THEMES[background])
    return spec


def _execute(code: str, scope: dict[str, Any]) -> Any:
    """Run ``code`` in ``scope`` and return its last line's value, if it is an expression."""
    tree = ast.parse(code)
    last = tree.body[-1] if tree.body else None
    if isinstance(last, ast.Expr):
        tree.body.pop()
    exec(compile(tree, "<docs>", "exec"), scope)
    if not isinstance(last, ast.Expr):
        return None
    return eval(compile(ast.Expression(last.value), "<docs>", "eval"), scope)


@contextmanager
def _theme(background: Background) -> Iterator[None]:
    """Run under the background's theme. In the dark session, enabling the light gestalt theme
    enables the dark one, however the block asks (``gestalt.use_theme()``, ``use_theme`` imported
    from either module, or ``alt.theme.enable``), so a page that turns the theme on still follows
    the site's toggle."""
    enable = alt.theme.enable

    def enable_dark(name: str | None = None, **options: Any) -> Any:
        return enable(THEMES["dark"] if name == THEMES["light"] else name, **options)

    redirected = (
        patch.object(alt.theme, "enable", enable_dark) if background == "dark" else nullcontext()
    )
    enable(THEMES[background])
    try:
        with redirected:
            yield
    finally:
        enable("default")


def chart_html(charts: dict[Background, Any]) -> str:
    """A chart on the site: its spec for each background, drawn by ``javascripts/charts.js`` on
    the one the site shows, and its ``check()`` result on each."""
    specs = "".join(
        f'<script type="application/json" data-background="{background}">'
        f"{json.dumps(_spec(chart, background))}</script>"
        for background, chart in charts.items()
    )
    verdicts = "".join(
        f'<div class="verdict-on" data-background="{background}">'
        f"{build_gallery.layout_verdict(_made(chart), THEMES[background])}</div>"
        for background, chart in charts.items()
    )
    return f'<div class="gestalt-chart"><div class="vis"></div>{specs}</div>{verdicts}'


def _made(chart: Any) -> Callable[[], Any]:
    """A chart already built, in the shape ``build_gallery`` takes: a function that makes it."""
    return lambda: chart


def stylesheet() -> str:
    """The site in gestalt's own colors: its backgrounds and ink, links in the Highlight, and each
    chart's ``check()`` result shown for the background the site shows. The header loses its
    shadow for a hairline, Material's lighter text takes the ink at its own opacities (54, 32 and
    7%), and charts sit ``SPACING[2]`` px from the text around them, the step
    between groups (ADR 0004); the rest is Material's. gestalt's own choices."""
    schemes: dict[Background, str] = {"light": "default", "dark": "slate"}
    palettes = "".join(
        f'[data-md-color-scheme="{scheme}"]{{'
        f"--md-default-bg-color:{BACKGROUND_COLORS[background]};"
        f"--md-default-fg-color:{INK[background]};"
        f"--md-default-fg-color--light:{INK[background]}8a;"
        f"--md-default-fg-color--lighter:{INK[background]}52;"
        f"--md-default-fg-color--lightest:{INK[background]}12;"
        f"--md-typeset-color:{INK[background]};"
        f"--md-primary-fg-color:{BACKGROUND_COLORS[background]};"
        f"--md-primary-bg-color:{INK[background]};"
        f"--md-accent-fg-color:{highlight(background == 'dark')};"
        f"--md-typeset-a-color:{highlight(background == 'dark')};}}"
        f'[data-md-color-scheme="{scheme}"] .verdict-on:not([data-background="{background}"])'
        "{display:none}"
        for background, scheme in schemes.items()
    )
    return (
        palettes
        + ".md-header{box-shadow:none;border-bottom:1px solid var(--md-default-fg-color--lightest)}"
        + f".gestalt-chart{{margin:{SPACING[2]}px 0}}.gestalt-chart .vis{{width:100%}}"
        + ".grid.cards img{width:100%;height:auto}"
        + ".output code{white-space:pre-wrap}"
        + ".verdict{font-size:.7rem;color:var(--md-default-fg-color--light)}"
    )
