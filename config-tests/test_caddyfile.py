"""Nagłówki bezpieczeństwa i blokada konsoli Keycloaka w konfiguracji reverse proxy (frontend/Caddyfile).

Plik czytamy małym parserem bloków, a nie wyszukiwaniem tekstu: nagłówek w komentarzu albo w bloku,
który dotyczy tylko części adresów, nie może zaliczyć testu.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path

import pytest

CADDYFILE = Path(__file__).resolve().parents[1] / "frontend" / "Caddyfile"
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|\S+')


@dataclass
class Directive:
    """Linia Caddyfile (słowa) i jej blok w nawiasach klamrowych, jeśli go ma."""
    words: list[str]
    block: list["Directive"] = field(default_factory=list)


def _words(line: str) -> list[str]:
    words = []
    for token in TOKEN.findall(line):
        if token.startswith("#"):   # komentarz do końca linii
            break
        words.append(token[1:-1] if len(token) > 1 and token[0] == token[-1] == '"' else token)
    return words


def parse(text: str) -> list[Directive]:
    root = Directive([])
    stack = [root]
    for line in text.splitlines():
        words = _words(line)
        if not words:
            continue
        if words == ["}"]:
            stack.pop()
            continue
        opens = words[-1] == "{"
        directive = Directive(words[:-1] if opens else words)
        stack[-1].block.append(directive)
        if opens:
            stack.append(directive)
    assert stack == [root], "niedomknięty blok w Caddyfile"
    return root.block


def headers_in(block: list[Directive]) -> dict[str, str]:
    """Nagłówki ustawiane w tym bloku dla wszystkich odpowiedzi, bez zagnieżdżonych bloków i matcherów."""
    found = {}
    for directive in block:
        if directive.words[0] != "header":
            continue
        entries = [d.words for d in directive.block] if directive.block else [directive.words[1:]]
        for words in entries:
            if len(words) == 2 and words[0][0] not in "@/*-":
                found[words[0].lstrip("+?>").lower()] = words[1]
    return found


def require(headers: dict[str, str], name: str, where: str) -> str:
    assert name.lower() in headers, f"Brak nagłówka {name} ({where}); są tylko: {sorted(headers)}"
    return headers[name.lower()]


@pytest.fixture(scope="module")
def site() -> list[Directive]:
    [block] = parse(CADDYFILE.read_text(encoding="utf-8"))
    return block.block


def _handle(site, *path: str) -> list[Directive]:
    [directive] = [d for d in site if d.words == ["handle", *path]]
    return directive.block


@pytest.fixture(scope="module")
def global_headers(site) -> dict[str, str]:
    return headers_in(site)


@pytest.fixture(scope="module")
def page_headers(site) -> dict[str, str]:
    # Strony aplikacji obsługuje „handle” bez ścieżki; Keycloak ustawia własne CSP dla swoich stron.
    return headers_in(_handle(site))


@pytest.fixture(scope="module")
def csp(page_headers) -> dict[str, list[str]]:
    policy = require(page_headers, "Content-Security-Policy", "strony aplikacji")
    directives = (part.split() for part in policy.split(";") if part.strip())
    return {name: sources for name, *sources in directives}


def test_hsts_co_najmniej_rok(global_headers):
    value = require(global_headers, "Strict-Transport-Security", "wszystkie odpowiedzi")
    max_age = re.search(r"max-age=(\d+)", value)
    assert max_age and int(max_age.group(1)) >= 31_536_000, value


@pytest.mark.parametrize(("directive", "sources"), [
    ("default-src", ["'self'"]),
    ("script-src", ["'self'"]),       # dokładnie 'self', więc bez 'unsafe-inline' i 'unsafe-eval'
    ("frame-ancestors", ["'self'"]),
    ("object-src", ["'none'"]),
])
def test_csp_ogranicza_zrodla(csp, directive, sources):
    assert csp.get(directive) == sources


@pytest.mark.parametrize("forbidden", ["'unsafe-inline'", "'unsafe-eval'"])
def test_csp_nie_pozwala_na_skrypty_inline_i_eval(csp, forbidden):
    assert forbidden not in csp["script-src"]


def test_nosniff_dla_wszystkich_odpowiedzi(global_headers):
    assert require(global_headers, "X-Content-Type-Options", "wszystkie odpowiedzi") == "nosniff"


def test_referrer_policy_dla_wszystkich_odpowiedzi(global_headers):
    value = require(global_headers, "Referrer-Policy", "wszystkie odpowiedzi")
    assert value and value != "unsafe-url"


def test_strony_aplikacji_nie_do_osadzenia_na_obcych_stronach(page_headers):
    assert require(page_headers, "X-Frame-Options", "strony aplikacji") == "SAMEORIGIN"


def test_konsola_administracyjna_keycloaka_zablokowana(site):
    idp = _handle(site, "/idp/*")
    matchers = {d.words[0]: d.words[2:] for d in idp if d.words[0].startswith("@") and d.words[1] == "path"}
    # respond @matcher "treść" status – Caddy wykonuje respond przed reverse_proxy.
    blocked = [path for d in idp if d.words[0] == "respond" and d.words[-1] in ("403", "404")
               for path in matchers.get(d.words[1], [])]
    assert {"/idp/admin", "/idp/admin/*"} <= set(blocked), f"zablokowane ścieżki: {blocked}"


def test_parser_pomija_komentarze_i_wskazuje_brakujacy_naglowek():
    [example] = parse('example.pl {\n\theader {\n\t\t# X-Content-Type-Options "nosniff"\n\t\tReferrer-Policy "no-referrer"\n\t}\n}')
    headers = headers_in(example.block)
    assert headers == {"referrer-policy": "no-referrer"}
    with pytest.raises(AssertionError, match="Brak nagłówka X-Content-Type-Options"):
        require(headers, "X-Content-Type-Options", "przykład")
