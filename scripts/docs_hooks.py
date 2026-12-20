"""MkDocs hooks for gestalt's documentation site (spec #91), named in ``mkdocs.yml``.

Every ``python`` block on the site runs at build time through markdown-exec, its code shown
above what it gives: what it prints, and, when its last line is a chart, the chart, live. Each
page runs its blocks in order, in two sessions: one on the light background and one on the dark,
so each chart is drawn for both and the site's toggle swaps them. A session starts under
gestalt's theme, or under Altair's own on a page whose front matter says ``starting_theme:
altair``, and draws each chart under the theme its blocks have left on, as a notebook does.
A block that raises fails the strict build. A block that says it ``fails="on purpose"`` marks
its chart as failing ``check()`` to show what the check finds; ``tests/test_site.py`` holds every
other chart on the site to passing.

A ``pipeline`` block runs its lines as a shell would, each ``gestalt`` Command fed the one
before it, in a folder holding the example data as CSV files (``sales.csv``, ``last_month.csv``
…): it shows what its Commands write on stderr, as a terminal would, and the image the line
writes to an ``.svg`` or ``.png`` file. A Command that exits other than 0 fails the strict
build, but in a block that says it ``fails="on purpose"``, which must. The Command line
reference lists each Command's ``--help``, where its page asks for it with ``<!-- commands -->``.

The hooks also write the stylesheet that gives the site gestalt's own colors, the Glossary page
from ``GLOSSARY.md``, a thumbnail of each Form for the home page's grid, and the Explanation pages'
figures, each where its page asks for it with ``<!-- figure: name -->``. They list the ADRs and
the research notes in the nav from their folders, and keep the old gallery's address, which sends
its links on through ``javascripts/old-links.js``.
"""

import argparse
import ast
import base64
import html
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import warnings
from collections.abc import Callable, Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple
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
from gestalt import cli, layout
from gestalt.check import check
from gestalt.palettes import (
    BACKGROUND_COLORS,
    Background,
    categorical,
    diverging,
    highlight,
    sequential,
)
from gestalt.theme import INK, SPACING

sys.path.insert(0, str(Path(__file__).parent))
import docs_examples as examples  # noqa: E402

THEMES: dict[Background, str] = {"light": gestalt.THEME_NAME, "dark": gestalt.DARK_THEME_NAME}
"""The Altair theme each session runs under, by the background it draws on."""


@dataclass
class Session:
    """A page's blocks so far on one background."""

    scope: dict[str, Any]
    """The names they have made."""
    theme: str
    """The Altair theme they have left on."""


Sessions = dict[Background, Session]
"""A page's two sessions, by background."""

_sessions: "WeakKeyDictionary[Markdown, Sessions]" = WeakKeyDictionary()
_this_pages_themes: dict[Background, str] = THEMES
"""The themes the sessions of the page being built start under. ``on_page_markdown`` sets them,
and the page's first ``python`` block, which MkDocs renders next, reads them."""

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
ALTAIR_THEMES: dict[Background, str] = {"light": "default", "dark": "dark"}
"""Altair's own themes, by the background they draw on: what a chart looks like before gestalt."""
STARTING_THEMES = {"gestalt": THEMES, "altair": ALTAIR_THEMES}
"""The themes a page's sessions can start under, by the name its front matter gives."""
ON_DARK = {themes["light"]: themes["dark"] for themes in STARTING_THEMES.values()}
"""The dark counterpart of each light theme, which a block turns on in the dark session."""


class Drawing(NamedTuple):
    """A chart drawn on one background, as the site shows it."""

    spec: dict[str, Any]
    """Its Vega-Lite spec, sized to its container."""
    verdict: str
    """Its ``check()`` result, as HTML."""


Drawings = dict[Background, Drawing]
"""A chart drawn on each background it is shown on."""
FIGURE = re.compile(r"<!-- figure: ([a-z-]+) -->")
"""Where a page asks for one of ``FIGURES``."""
NAV_FOLDERS = {"Design decisions": "adr", "Research": "research"}
"""The Explanation sections the nav lists from a folder of ``docs/``, every page in it in order."""


COMMANDS_HELP = "<!-- commands -->"
"""Where the Command line reference takes each Command's ``--help``."""
HELP_COLUMNS = 80
"""The width, in characters, the ``--help`` on the site is wrapped at: a terminal's own."""
GESTALT = Path(sys.executable).parent
"""The folder of the Python running the build, beside which ``gestalt`` is installed."""


def on_config(config: MkDocsConfig) -> MkDocsConfig:
    """Run every ``python`` block through ``run_block`` and every ``pipeline`` block through
    ``run_pipeline``, with the ``gestalt`` installed beside the build's Python found first, and
    list the ADRs and research notes under Explanation."""
    fences = config.mdx_configs.setdefault("pymdownx.superfences", {})
    fences.setdefault("custom_fences", []).extend(
        [
            {"name": "python", "class": "python", "format": python_fence},
            {"name": "pipeline", "class": "pipeline", "format": pipeline_fence},
        ]
    )
    os.environ["PATH"] = os.pathsep.join([str(GESTALT), os.environ.get("PATH", "")])
    docs = Path(config.docs_dir)
    explanation = next(s["Explanation"] for s in config.nav or [] if "Explanation" in s)
    for title, folder in NAV_FOLDERS.items():
        pages = sorted(f"{folder}/{page.name}" for page in (docs / folder).glob("*.md"))
        explanation.append({title: pages})
    return config


def on_files(files: Files, config: MkDocsConfig) -> Files:
    """Add the generated stylesheet, the Glossary page, the Forms' thumbnails and the single-page
    gallery's old address to the site."""
    files.append(File.generated(config, "stylesheets/gestalt.css", content=stylesheet()))
    files.append(File.generated(config, "reference/glossary.md", content=glossary()))
    for form in FORMS:
        code = first_example(Path(config.docs_dir) / "reference" / f"{form}.md")
        for background in THEMES:
            png = thumbnail(code, background)
            files.append(File.generated(config, f"thumbnails/{form}-{background}.png", content=png))
    files.append(File.generated(config, "gallery/index.html", content=OLD_GALLERY))
    return files


OLD_GALLERY = """<!DOCTYPE html>
<meta charset="utf-8">
<title>gestalt</title>
<script>location.replace("../" + location.hash);</script>
<p>The gallery is now the <a href="../">docs site</a>.</p>
"""
"""The page at the old gallery's address: it sends each link on to the home page, whose
``javascripts/old-links.js`` takes a link to one of the gallery's sections to its new page."""


def on_page_markdown(markdown: str, page: Page, **_: Any) -> str:
    """Start the page's sessions under the theme its front matter names, and put the grid of
    Forms where the home page asks for it and each figure where its page asks for it."""
    global _this_pages_themes
    starting = page.meta.get("starting_theme", "gestalt")
    if starting not in STARTING_THEMES:
        raise ValueError(
            f"A page's starting_theme is one of {', '.join(STARTING_THEMES)}, not {starting!r}."
        )
    _this_pages_themes = STARTING_THEMES[starting]
    if page.is_homepage:
        markdown = markdown.replace(FORMS_GRID, forms_grid())
    markdown = markdown.replace(COMMANDS_HELP, commands_help())
    return FIGURE.sub(lambda found: FIGURES[found.group(1)](), markdown)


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


def commands_help() -> str:
    """A section per Command, ``gestalt`` itself first: its ``--help``, ``HELP_COLUMNS`` wide."""
    parser = cli.parser()
    # argparse keeps the parsers it adds on the action that adds them; it lists them nowhere else.
    action = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    helps = {"gestalt": parser, **{f"gestalt {name}": sub for name, sub in action.choices.items()}}
    with patch.dict(os.environ, {"COLUMNS": str(HELP_COLUMNS)}):
        return "".join(
            f"## {name}\n\n```text\n{command.format_help().strip()}\n```\n\n"
            for name, command in helps.items()
        )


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
        session = Session(_starting_globals(), THEMES[background])
        chart = _run_on(code, session, background)
    spec = layout.at_width(examples.spec(_made(chart), session.theme), THUMBNAIL_WIDTH)
    png: bytes = vlc.vegalite_to_png(spec, scale=2)
    return png


def python_fence(
    source: str,
    language: str,
    class_name: str,
    options: dict[str, Any],
    md: Markdown,
    attrs: dict[str, str] | None = None,
    **_: Any,
) -> Markup:
    """A ``python`` block: its code, then what running it gives. The code is shown as a ``py``
    block, which highlights the same, since a ``python`` block would come back here and run
    again. A block written ``{.python fails="on purpose"}`` shows a chart that fails ``check()``."""
    sessions = _sessions.setdefault(
        md,
        {
            background: Session(_starting_globals(), _this_pages_themes[background])
            for background in THEMES
        },
    )
    fails = _fails(attrs, "python")

    def run(code: str, **__: Any) -> str:
        return run_block(code, sessions, fails=fails)

    rendered: Markup = base_format(
        language="py", run=run, code=source, md=md, html=True, source="above"
    )
    return rendered


def pipeline_fence(
    source: str,
    language: str,
    class_name: str,
    options: dict[str, Any],
    md: Markdown,
    attrs: dict[str, str] | None = None,
    **_: Any,
) -> Markup:
    """A ``pipeline`` block: its lines, shown as ``sh``, then what running them gives. A block
    written ``{.pipeline fails="on purpose"}`` shows a Command that refuses."""
    fails = _fails(attrs, "pipeline")

    def run(code: str, **__: Any) -> str:
        return run_pipeline(code, fails=fails)

    rendered: Markup = base_format(
        language="sh", run=run, code=source, md=md, html=True, source="above"
    )
    return rendered


def _fails(attrs: dict[str, str] | None, kind: str) -> bool:
    """Whether a block of ``kind`` says it ``fails="on purpose"``; any other value is a mistake."""
    fails = (attrs or {}).get("fails")
    if fails not in (None, "on purpose"):
        raise ValueError(f'A {kind} block fails="on purpose" or says nothing, not {fails!r}.')
    return fails is not None


IMAGES = {".svg": "image/svg+xml", ".png": "image/png"}
"""The files a pipeline writes that its block shows, by their media type."""


def run_pipeline(code: str, fails: bool = False) -> str:
    """Run each line of ``code`` as a shell would, in a folder holding the example data as CSV,
    and return what the lines give, as HTML: what their Commands wrote on stderr, then the image
    each line wrote to an ``IMAGES`` file. A Command that exits other than 0 raises, unless
    the block ``fails`` on purpose, where one must."""
    shown, failed = "", False
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        for frame_name, frame in examples.frames().items():
            frame.to_csv(folder / f"{frame_name}.csv", index=False, date_format="%Y-%m-%d")
        joined = re.sub(r"\\\n\s*", " ", code)  # a line ending in a backslash goes on
        for line in (line for line in joined.splitlines() if line.strip()):
            code_given, stderr, target = _run_line(line, folder)
            if code_given != 0 and not fails:
                raise ExecutionError(f"{line}: exit {code_given}: {stderr.strip()}")
            failed = failed or code_given != 0
            if stderr:
                shown += f'<pre class="output"><code>{html.escape(stderr.strip())}</code></pre>'
            if code_given == 0 and target is not None and target.suffix in IMAGES:
                data = base64.b64encode(target.read_bytes()).decode()
                shown += (
                    f'<img alt="{target.name}" src="data:{IMAGES[target.suffix]};base64,{data}">'
                )
    if fails and not failed:
        raise ExecutionError(
            'A pipeline block that fails="on purpose" has a Command that exited 0.'
        )
    return shown


COMMAND_TIMEOUT = 120
"""Seconds a Command in a pipeline block may run before the build gives up on it."""


def _run_line(line: str, folder: Path) -> tuple[int, str, Path | None]:
    """Run one line of Commands joined by ``|``, reading the file after ``<`` and writing the
    file after ``>``, in ``folder``, as a shell does: each Command runs on what the one before
    wrote, nothing if it failed. Return the exit code of the first that failed (bash's
    ``pipefail``), else 0; what they all wrote on stderr; and the file written, if any."""
    stages: list[list[str]] = [[]]
    source = target = None
    tokens = iter(shlex.split(line))
    for token in tokens:
        if token == "|":
            stages.append([])
        elif token in ("<", ">"):
            named = folder / next(tokens)
            source, target = (named, target) if token == "<" else (source, named)
        else:
            stages[-1].append(token)
    if any(stage[:1] != ["gestalt"] for stage in stages):
        raise ValueError(f"A pipeline block runs only gestalt Commands, not: {line}")
    data = b"" if source is None else source.read_bytes()
    exit_code, stderr = 0, ""
    for stage in stages:
        command = [str(GESTALT / "gestalt"), *stage[1:]]
        ran = subprocess.run(
            command, input=data, capture_output=True, cwd=folder, timeout=COMMAND_TIMEOUT
        )
        stderr += ran.stderr.decode().replace("\r\n", "\n")
        exit_code = exit_code or ran.returncode
        data = ran.stdout
    if target is not None and exit_code == 0:
        target.write_bytes(data)
    return exit_code, stderr, target


def _starting_globals() -> dict[str, Any]:
    """What every page's blocks start with: ``gestalt``, and the example data by name."""
    return {"gestalt": gestalt, **examples.frames()}


def run_block(code: str, sessions: Sessions, fails: bool = False) -> str:
    """Run ``code`` in each background's session and return what it gives, as HTML: what it
    printed and the warnings it raised (in the light session), then its last line's chart, if it
    is one, drawn under the theme the session has on; a chart that ``fails`` ``check()`` on
    purpose says so."""
    printed, results = "", {}
    for background, session in sessions.items():
        scope = session.scope
        out: list[str] = []

        def print_into_out(*args: Any, out: list[str] = out, **_: Any) -> None:
            out.append(" ".join(map(str, args)))

        scope["print"] = print_into_out
        try:
            with warnings.catch_warnings(record=True) as raised:
                warnings.simplefilter("always")
                results[background] = _run_on(code, session, background)
        except Exception as error:
            raise ExecutionError(f"{type(error).__name__}: {error}") from error
        out.extend(f"{w.category.__name__}: {w.message}" for w in raised)
        if background == "light":
            printed = "\n".join(out)
    shown = f'<pre class="output"><code>{html.escape(printed)}</code></pre>' if printed else ""
    if all(isinstance(result, alt.TopLevelMixin) for result in results.values()):
        shown += chart_html(
            {
                background: drawing(_made(chart), sessions[background].theme)
                for background, chart in results.items()
            },
            fails,
        )
    return shown


def _run_on(code: str, session: Session, background: Background) -> Any:
    """Run ``code`` in the session under the theme it has on and return its last line's value."""
    with _theme(session, background):
        return _execute(code, session.scope)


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
def _theme(session: Session, background: Background) -> Iterator[None]:
    """Run under the theme the session has on, and keep the one its block leaves on. In the dark
    session, enabling a light theme enables its dark counterpart in ``ON_DARK``, however the block
    asks (``gestalt.use_theme()``, ``use_theme`` imported from either module, or
    ``alt.theme.enable``), so a page that turns a theme on still follows the site's toggle."""
    enable = alt.theme.enable

    def enable_dark(name: str | None = None, **options: Any) -> Any:
        return enable(ON_DARK.get(name, name) if name else name, **options)

    redirected = (
        patch.object(alt.theme, "enable", enable_dark) if background == "dark" else nullcontext()
    )
    enable(session.theme)
    try:
        with redirected:
            yield
    finally:
        session.theme = alt.theme.active
        enable("default")


def chart_html(drawings: Drawings, fails: bool = False) -> str:
    """A chart on the site, drawn by ``javascripts/charts.js``: on the background the site shows
    if it is drawn on both, else on its one background, with its ``check()`` result. A chart that
    ``fails`` ``check()`` on purpose, to show what the check finds, says so."""
    specs = "".join(
        f'<script type="application/json" data-background="{background}">'
        f"{_escaped(json.dumps(spec))}</script>"
        for background, (spec, _) in drawings.items()
    )
    toggled = len(drawings) > 1
    verdicts = "".join(
        f'<div class="verdict-on"{_shown_on(background) if toggled else ""}>{verdict}</div>'
        for background, (_, verdict) in drawings.items()
    )
    on_purpose = ' data-fails="on purpose"' if fails else ""
    return f'<div class="gestalt-chart"{on_purpose}><div class="vis"></div>{specs}</div>{verdicts}'


def _escaped(spec: str) -> str:
    """A spec's JSON, safe inside a script element: no ``</`` can end it early."""
    return spec.replace("</", r"<\/")


def _shown_on(background: Background) -> str:
    """The attribute that shows a ``check()`` result only while the site shows ``background``."""
    return f' data-background="{background}"'


def drawing(make: Callable[[], Any], theme: str) -> Drawing:
    """The chart ``make`` builds under the named theme, with its ``check()`` result."""
    return Drawing(examples.spec(make, theme), examples.layout_verdict(make, theme))


def drawings(
    make: Callable[[], Any],
    themes: dict[Background, str] = THEMES,
    on: tuple[Background, ...] = ("light", "dark"),
) -> Drawings:
    """The chart ``make`` builds, drawn on each background ``on`` under its theme in ``themes``."""
    return {background: drawing(make, themes[background]) for background in on}


def fails_then_passes(fails: Callable[[], Any], passes: Callable[[], Any]) -> str:
    """A chart that fails ``check()`` on purpose beside one that passes, each on the background
    the site shows."""
    return pair(chart_html(drawings(fails), fails=True), chart_html(drawings(passes)))


def pair(left: str, right: str, captions: tuple[str, str] = ("", "")) -> str:
    """Two figures side by side, each over its caption; one above the other on a phone."""
    cells = "".join(
        f"<figure>{figure}"
        + (f"<figcaption>{caption}</figcaption>" if caption else "")
        + "</figure>"
        for figure, caption in zip((left, right), captions, strict=True)
    )
    return f'<div class="pair">{cells}</div>'


def before_and_after() -> str:
    """The same chart under Altair's default theme and under gestalt's."""
    return pair(
        chart_html(drawings(examples.line_chart, ALTAIR_THEMES)),
        chart_html(drawings(examples.line_chart)),
        ("Altair's default", "gestalt"),
    )


def color_blind_table() -> str:
    """Each categorical palette as seen with normal vision and three simulated color-vision
    deficiencies, with its closest pair's ΔE2000."""
    head = "".join(
        f"<th>{vision}</th>"
        for vision in ("Palette", "Normal vision", "Protan", "Deutan", "Tritan")
    )
    rows = []
    for palette, label in [(examples.TABLEAU10, "Altair's default"), (categorical(), "gestalt")]:
        cells = "".join(
            f"<td>{examples.swatches([examples.simulate(c, vision) for c in palette.colors])}"
            f"<br>closest pair ΔE {examples.min_separation(palette.colors, vision):.1f}</td>"
            for vision in (None, "protan", "deutan", "tritan")
        )
        rows.append(f"<tr><th>{html.escape(label)}</th>{cells}</tr>")
    return _scrolling(
        f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )


def palette_table() -> str:
    """Each palette gestalt ships, and Vega's default, on its own background with its ``check()``
    result."""
    rows = []
    for palette in (
        categorical(),
        sequential(),
        diverging(),
        categorical(dark=True),
        sequential(dark=True),
        diverging(dark=True),
        examples.TABLEAU10,
    ):
        problems = check(palette)
        verdict = "passes every check" if not problems else f"{len(problems)} problems"
        rows.append(
            f"<tr><td>{html.escape(palette.name)}<br><small>{palette.kind} · "
            f"{palette.background}</small></td>"
            f"<td>{examples.swatches(palette.colors, BACKGROUND_COLORS[palette.background])}</td>"
            f"<td>{verdict}<br><small>{html.escape(palette.source)}</small></td></tr>"
        )
    head = "<tr><th>Palette</th><th>Colors</th><th>check()</th></tr>"
    return _scrolling(f"<table><thead>{head}</thead><tbody>{''.join(rows)}</tbody></table>")


def _scrolling(table: str) -> str:
    """A table that scrolls sideways inside the page when it is wider, as Material wraps the
    tables it renders from Markdown."""
    return f'<div class="md-typeset__scrollwrap"><div class="md-typeset__table">{table}</div></div>'


def kinds() -> str:
    """One chart of each kind of color, on light and on dark side by side."""
    return "".join(
        f"<h3>{html.escape(title)}</h3><p>{html.escape(note)}.</p>"
        + pair(
            chart_html(drawings(make, on=("light",))),
            chart_html(drawings(make, on=("dark",))),
            ("light", "dark"),
        )
        for title, note, make in examples.KINDS
    )


FIGURES: dict[str, Callable[[], str]] = {
    "before-and-after": before_and_after,
    "color-blind": color_blind_table,
    "palettes": palette_table,
    "kinds": kinds,
    "labels": lambda: fails_then_passes(examples.names_by_hand, examples.names_by_lines),
    "legend": lambda: fails_then_passes(examples.alphabetical_legend, examples.line_chart),
    "panels": lambda: fails_then_passes(
        lambda: examples.small_multiples(spacing=0), lambda: examples.small_multiples(spacing=None)
    ),
}
"""The figures the Explanation pages ask for, by name."""


def _made(chart: Any) -> Callable[[], Any]:
    """A chart already built, in the shape ``docs_examples`` takes: a function that makes it."""
    return lambda: chart


def stylesheet() -> str:
    """The site in gestalt's own colors: its backgrounds and ink, links in the Highlight, and each
    chart's ``check()`` result shown for the background the site shows. The header loses its
    shadow for a hairline, Material's lighter text takes the ink at its own opacities (54, 32 and
    7%), swatches are 16px squares 2px apart, pairs of charts stack below 600px, and charts sit
    ``SPACING[2]`` px from the text around them, the step between groups (ADR 0004); the rest is
    Material's. gestalt's own choices."""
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
        f'[data-md-color-scheme="{scheme}"] .verdict-on[data-background]'
        f':not([data-background="{background}"])'
        "{display:none}"
        for background, scheme in schemes.items()
    )
    return (
        palettes
        + ".md-header{box-shadow:none;border-bottom:1px solid var(--md-default-fg-color--lightest)}"
        + f".gestalt-chart{{margin:{SPACING[2]}px 0}}.gestalt-chart .vis{{width:100%}}"
        + ".grid.cards img{width:100%;height:auto}"
        + f".pair{{display:grid;grid-template-columns:1fr 1fr;gap:{SPACING[2]}px}}"
        + ".pair figure{margin:0;min-width:0;text-align:left}.gestalt-chart .vis{overflow-x:auto}"
        + "@media(max-width:600px){.pair{grid-template-columns:1fr}}"
        + ".sw{display:inline-flex;gap:2px;padding:4px;border-radius:4px;margin-bottom:4px}"
        + ".sw i{display:inline-block;width:16px;height:16px;border-radius:2px}"
        + ".output code{white-space:pre-wrap}"
        + ".verdict{font-size:.7rem;color:var(--md-default-fg-color--light)}"
    )
