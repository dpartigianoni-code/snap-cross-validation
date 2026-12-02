"""RNF02 uso su schermo stretto, RNF04 accessibilità WCAG 2.1 AA."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from .conftest import ROOT, add_expense

PAGES = (
    "/",
    "/expenses/new",
    "/refunds/new",
    "/balances",
    "/faq",
)
STYLE = (ROOT / "app" / "static" / "css" / "style.css").read_text(encoding="utf-8")
STYLE_RULES = re.sub(r"/\*.*?\*/", "", STYLE, flags=re.S)


class Collector(HTMLParser):
    """Raccoglie gli elementi utili ai controlli di accessibilità."""

    def __init__(self) -> None:
        super().__init__()
        self.controls: list[dict[str, str]] = []
        self.labels: list[dict[str, str]] = []
        self.ids: set[str] = set()
        self.tables = 0
        self.headings: list[str] = []
        self.images: list[dict[str, str]] = []
        self._stack: list[str] = []

    def handle_starttag(self, tag, attrs):
        values = {key: (value or "") for key, value in attrs}
        if "id" in values:
            self.ids.add(values["id"])
        if tag in {"input", "select", "textarea"}:
            values["__tag"] = tag
            self.controls.append(values)
        elif tag == "label":
            self.labels.append(values)
        elif tag == "table":
            self.tables += 1
        elif tag in {"h1", "h2", "h3", "h4"}:
            self.headings.append(tag)
        elif tag in {"img", "canvas"}:
            values["__tag"] = tag
            self.images.append(values)
        self._stack.append(tag)

    def handle_endtag(self, tag):
        if self._stack and self._stack[-1] == tag:
            self._stack.pop()


def parse(text: str) -> Collector:
    collector = Collector()
    collector.feed(text)
    return collector


@pytest.fixture()
def filled_client(client):
    add_expense(client)
    return client


class TestPageStructure:
    @pytest.mark.parametrize("url", PAGES)
    def test_language_and_viewport_are_declared(self, filled_client, url):
        text = filled_client.get(url).text
        assert re.search(r'<html lang="(it|en)">', text)
        assert 'name="viewport"' in text
        assert "width=device-width" in text

    @pytest.mark.parametrize("url", PAGES)
    def test_every_page_has_one_main_heading(self, filled_client, url):
        page = parse(filled_client.get(url).text)
        assert page.headings.count("h1") == 1

    @pytest.mark.parametrize("url", PAGES)
    def test_landmarks_and_skip_link(self, filled_client, url):
        text = filled_client.get(url).text
        assert 'href="#main"' in text
        assert '<main id="main"' in text
        assert "<nav aria-label=" in text
        assert "<header" in text and "<footer" in text

    def test_the_current_page_is_marked_in_the_navigation(self, filled_client):
        assert 'aria-current="page"' in filled_client.get("/").text


class TestFormsAreLabelled:
    @pytest.mark.parametrize("url", PAGES)
    def test_every_field_has_its_own_label(self, filled_client, url):
        page = parse(filled_client.get(url).text)
        labelled = {label.get("for") for label in page.labels}
        for control in page.controls:
            if control.get("type") == "hidden":
                continue
            identifier = control.get("id")
            assert identifier, (url, control)
            assert identifier in labelled, (url, identifier)

    @pytest.mark.parametrize("url", PAGES)
    def test_labels_point_to_an_existing_field(self, filled_client, url):
        page = parse(filled_client.get(url).text)
        for label in page.labels:
            target = label.get("for")
            if target:
                assert target in page.ids, (url, target)

    def test_error_messages_are_announced(self, client):
        response = add_expense(client, descr="")
        assert 'role="alert"' in response.text
        assert 'aria-invalid="true"' in response.text
        assert 'aria-describedby="error-descr"' in response.text

    def test_required_fields_are_marked(self, client):
        text = client.get("/expenses/new").text
        assert text.count("required") >= 5
        assert "sono obbligatori" in text


class TestChartAlternative:
    def test_the_chart_has_a_textual_alternative(self, filled_client):
        text = filled_client.get("/").text
        page = parse(text)
        canvas = next(item for item in page.images if item["__tag"] == "canvas")
        assert canvas.get("role") == "img"
        assert canvas.get("aria-label")
        # La tabella equivalente è sempre presente accanto al grafico.
        assert "Ripartizione delle spese per categoria" in text
        assert text.index("<canvas") < text.index("<table", text.index("<canvas"))

    def test_the_page_works_without_the_chart(self, filled_client):
        text = filled_client.get("/").text
        # I totali sono leggibili anche se il grafico non viene disegnato.
        assert "Totale per categoria" in text
        assert "Spesa alimentare" in text


class TestKeyboardAndContrast:
    def test_focus_is_always_visible(self):
        assert ":focus-visible" in STYLE
        assert re.search(r":focus-visible\s*\{[^}]*outline:\s*3px solid", STYLE)

    def test_no_element_removes_the_outline_without_a_replacement(self):
        for match in re.finditer(r"([^{}]+)\{([^}]*outline:\s*none[^}]*)\}", STYLE_RULES):
            selector = match.group(1).strip().splitlines()[-1].strip()
            assert selector in {":focus:not(:focus-visible)", "main:focus", "fieldset:focus"}

    def test_interaction_does_not_depend_on_scripts(self, filled_client):
        # Nessun gestore di evento in linea: tutto funziona anche senza JavaScript.
        for url in PAGES:
            text = filled_client.get(url).text
            assert "onclick=" not in text
            assert "javascript:" not in text

    def test_the_delete_confirmation_is_a_real_page(self, filled_client):
        page = filled_client.get("/").text
        match = re.search(r'href="(/expenses/\d+/delete)"', page)
        assert match
        confirmation = filled_client.get(match.group(1))
        assert confirmation.status_code == 200
        assert "<form" in confirmation.text


class TestNarrowScreens:
    def test_layout_is_fluid(self):
        assert "max-width: 62rem" in STYLE
        assert "@media (max-width: 26rem)" in STYLE

    def test_wide_content_scrolls_inside_its_own_box(self, filled_client):
        text = filled_client.get("/").text
        assert 'class="table-wrap" role="region" tabindex="0"' in text
        assert re.search(r"\.table-wrap\s*\{[^}]*overflow-x:\s*auto", STYLE)

    def test_tables_are_never_left_outside_a_scrollable_box(self, filled_client):
        for url in PAGES:
            text = filled_client.get(url).text
            for position in (m.start() for m in re.finditer("<table", text)):
                before = text[:position]
                assert before.rfind("table-wrap") > before.rfind("</div>")

    def test_no_fixed_pixel_width_forces_horizontal_scrolling(self):
        for match in re.finditer(r"width:\s*(\d+)px", STYLE):
            assert int(match.group(1)) <= 320


def _luminance(color: str) -> float:
    channels = color.lstrip("#")
    parts = []
    for start in (0, 2, 4):
        value = int(channels[start : start + 2], 16) / 255
        parts.append(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(foreground: str, background: str) -> float:
    first, second = _luminance(foreground), _luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


def palette() -> dict[str, str]:
    return dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-f]{6});", STYLE_RULES))


class TestContrast:
    @pytest.mark.parametrize(
        ("foreground", "background", "minimum"),
        [
            ("ink-primary", "surface", 4.5),
            ("ink-primary", "page-plane", 4.5),
            ("ink-secondary", "surface", 4.5),
            ("ink-secondary", "page-plane", 4.5),
            ("link", "page-plane", 4.5),
            ("link", "surface", 4.5),
            ("link-strong", "page-plane", 4.5),
            ("danger", "page-plane", 4.5),
            ("danger", "error-bg", 4.5),
            ("ink-primary", "warning-bg", 4.5),
            ("ink-primary", "notice-bg", 4.5),
            ("ink-secondary", "surface", 3.0),
            ("link-strong", "page-plane", 3.0),
            ("accent", "page-plane", 3.0),
        ],
    )
    def test_text_and_controls_meet_level_aa(self, foreground, background, minimum):
        colors = palette()
        value = contrast(colors[foreground], colors[background])
        assert value >= minimum, f"{foreground} su {background}: {value:.2f}"

    @pytest.mark.parametrize("background", ["accent", "link-strong", "danger"])
    def test_white_text_on_coloured_buttons(self, background):
        assert contrast("#ffffff", palette()[background]) >= 4.5


class TestStyleIsSeparate:
    def test_no_inline_styles_in_the_templates(self):
        for path in sorted(Path(ROOT / "app" / "templates").glob("*.html")):
            text = path.read_text(encoding="utf-8")
            assert "style=" not in text, path.name
            assert "<style" not in text, path.name
