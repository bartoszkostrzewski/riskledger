"""Silnik raportów PDF: treść, metadane, strefa czasowa i blokada zasobów spoza szablonów."""
import io
from datetime import date, datetime, timezone

import pytest
from jinja2 import UndefinedError
from pypdf import PdfReader

from app.reports.pdf import TEMPLATES, ReportMeta, TemplateFilesOnly, environment, format_date, format_datetime, html_to_pdf

META = ReportMeta(title="Rejestr ryzyk – próba", author="Rita Manager",
                  generated_at=datetime(2026, 11, 29, 21, 30, tzinfo=timezone.utc))


def render(body: str, **context) -> bytes:
    """Treść w szablonie bazowym (jak każdy raport) → PDF."""
    template = environment.from_string('{% extends "base.html" %}{% block content %}' + body + "{% endblock %}")
    return html_to_pdf(template.render(title=META.title, author=META.author, generated_at=META.generated_at,
                                       classification=META.classification, **context))


def text_of(pdf: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)


def test_pdf_with_polish_text_metadata_and_footer():
    pdf = render("<h1>Zażółć gęślą jaźń</h1>")
    assert pdf.startswith(b"%PDF")
    text = text_of(pdf)
    assert "Zażółć gęślą jaźń" in text
    # Stopka: klauzula, czas lokalny (UTC+1 zimą) i numeracja stron.
    assert "Dokument wewnętrzny – poufny · wygenerowano 29.11.2026 22:30 · Rita Manager" in text
    assert "Strona 1 z 1" in text
    metadata = PdfReader(io.BytesIO(pdf)).metadata
    assert metadata.title == "Rejestr ryzyk – próba" and metadata.author == "Rita Manager"


def test_user_text_is_escaped_not_interpreted():
    pdf = render("<p>{{ note }}</p>", note='<b>pogrubione</b><img src="http://example.com/x.png">')
    assert '<b>pogrubione</b><img src="http://example.com/x.png">' in text_of(pdf)


def test_stylesheet_outside_templates_is_not_loaded(tmp_path):
    """Gdyby arkusz został wczytany, w PDF pojawiłby się tekst „WYCIEK” (dowód, że blokada działa)."""
    evil = tmp_path / "evil.css"
    evil.write_text('body::before { content: "WYCIEK"; }', encoding="utf-8")
    pdf = render(f'<link rel="stylesheet" href="{evil.as_uri()}"><p>Treść raportu</p>')
    text = text_of(pdf)
    assert "Treść raportu" in text and "WYCIEK" not in text


def test_stylesheet_from_templates_is_loaded():
    # report.css z katalogu szablonów działa: nagłówek tabeli jest pisany wielkimi literami (text-transform).
    assert "AKTYWO" in text_of(render("<table><thead><tr><th>Aktywo</th></tr></thead><tbody></tbody></table>"))


@pytest.mark.parametrize("url", [
    "http://169.254.169.254/latest/meta-data/",   # metadane chmury: klasyczny cel SSRF
    "https://example.com/logo.png",
    "ftp://example.com/plik",
    "file:///etc/passwd",
    (TEMPLATES / ".." / "pdf.py").resolve().as_uri(),   # wyjście z katalogu szablonów przez ..
])
def test_fetcher_refuses_everything_but_template_files(url):
    with pytest.raises(ValueError):
        TemplateFilesOnly().fetch(url)


def test_fetcher_allows_template_files_and_data_urls():
    assert TemplateFilesOnly().fetch((TEMPLATES / "report.css").as_uri()) is not None
    assert TemplateFilesOnly().fetch("data:text/plain,ok") is not None


def test_missing_variable_stops_rendering():
    # Literówka w szablonie ma przerwać generowanie, a nie dać pustą komórkę w raporcie.
    with pytest.raises(UndefinedError):
        render("<p>{{ brak_takiej_zmiennej }}</p>")


@pytest.mark.parametrize("value, expected", [
    (datetime(2026, 7, 1, 10, 0, tzinfo=timezone.utc), "01.07.2026 12:00"),   # lato: UTC+2
    (datetime(2026, 1, 15, 23, 30, tzinfo=timezone.utc), "16.01.2026 00:30"),  # zima: UTC+1, zmiana daty
    (datetime(2026, 1, 15, 23, 30), "16.01.2026 00:30"),                        # bez strefy = UTC
    (None, "—"),
])
def test_datetime_in_organisation_timezone(value, expected):
    assert format_datetime(value) == expected


def test_date_formatting():
    assert format_date(date(2026, 3, 5)) == "05.03.2026"
    assert format_date(datetime(2026, 3, 5, 23, 30, tzinfo=timezone.utc)) == "06.03.2026"
    assert format_date(None) == "—"
