"""Silnik raportów: szablon Jinja2 (HTML/CSS) → PDF przez WeasyPrint.

Raport to zwykła strona HTML ze stylami dla druku (@page), więc wygląd zmienia się w CSS, a nie w kodzie.
Moduł nie zna bazy ani HTTP: dostaje gotowe dane i zwraca bajty PDF.

Bezpieczeństwo: raporty zawierają teksty wpisane przez użytkowników (opisy ryzyk, uzasadnienia).
- Jinja2 escapuje HTML, więc tekst nie staje się znacznikami.
- WeasyPrint wczytuje wyłącznie pliki z katalogu szablonów i adresy `data:`. Bez tego `<img src="http://…">`
  kazałby serwerowi pobrać dowolny adres z sieci wewnętrznej (SSRF), a `file:///…` odczytać plik z dysku.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from weasyprint import HTML
from weasyprint.urls import URLFetcher

from app.core.config import settings

TEMPLATES = Path(__file__).parent / "templates"
DEFAULT_CLASSIFICATION = "Dokument wewnętrzny – poufny"


def _local(value: datetime) -> datetime:
    """Czas w strefie organizacji; daty bez strefy traktujemy jak UTC (tak zapisuje je aplikacja)."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(ZoneInfo(settings.report_timezone))


def format_datetime(value: datetime | None) -> str:
    return _local(value).strftime("%d.%m.%Y %H:%M") if value else "—"


def format_date(value: date | datetime | None) -> str:
    if value is None:
        return "—"
    if isinstance(value, datetime):
        value = _local(value).date()
    return value.strftime("%d.%m.%Y")


environment = Environment(
    loader=FileSystemLoader(TEMPLATES),
    autoescape=select_autoescape(["html"]),
    # Literówka w nazwie zmiennej ma przerwać generowanie, a nie dać po cichu pustą komórkę w raporcie.
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
environment.filters["datetime"] = format_datetime
environment.filters["date"] = format_date


class TemplateFilesOnly(URLFetcher):
    """Pobieranie zasobów tylko z katalogu szablonów (CSS, obrazy) i z adresów `data:`."""

    def __init__(self) -> None:
        super().__init__(allowed_protocols={"file", "data"}, allow_redirects=False)

    def fetch(self, url: str, headers: dict | None = None):
        parts = urlsplit(url)
        if parts.scheme == "file":
            path = Path(unquote(parts.path)).resolve()
            if not path.is_relative_to(TEMPLATES.resolve()):
                raise ValueError(f"Raport nie może wczytywać plików spoza szablonów: {url}")
        return super().fetch(url, headers)


@dataclass(frozen=True)
class ReportMeta:
    """Dane wspólne dla każdego raportu: tytuł i autor trafiają też do metadanych pliku PDF."""
    title: str
    author: str
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    classification: str = DEFAULT_CLASSIFICATION


def render_html(template: str, meta: ReportMeta, **context: Any) -> str:
    return environment.get_template(template).render(
        title=meta.title, author=meta.author, generated_at=meta.generated_at,
        classification=meta.classification, **context,
    )


def html_to_pdf(html: str) -> bytes:
    # base_url wskazuje katalog szablonów: <link href="report.css"> działa bez pełnej ścieżki.
    return HTML(string=html, base_url=str(TEMPLATES) + "/", url_fetcher=TemplateFilesOnly()).write_pdf()


def render_pdf(template: str, meta: ReportMeta, **context: Any) -> bytes:
    """Szablon z `templates/` + dane → PDF (bajty gotowe do wysłania w odpowiedzi HTTP)."""
    return html_to_pdf(render_html(template, meta, **context))
