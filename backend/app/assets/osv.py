"""Klient OSV.dev (https://osv.dev): które wersje pakietów mają znane podatności i jaki jest ich opis.

Do OSV wysyłamy wyłącznie ekosystem, nazwę i wersję pakietu – żadnych danych o organizacji ani aktywach.
`POST /v1/querybatch` zwraca same identyfikatory podatności (do 1000 pakietów naraz), a szczegóły
(`GET /v1/vulns/{id}`) pobieramy tylko dla podatności nieznanych albo zmienionych od ostatniego razu.
Błędy sieci i przeciążenia (429, 5xx) ponawiamy z rosnącym odstępem; trwały błąd zgłaszamy wyżej.
"""
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx

from app.assets import cvss

DEFAULT_URL = "https://api.osv.dev"
BATCH_SIZE = 1000          # limit OSV dla querybatch
MAX_PAGES = 10             # pakiet z bardzo długą listą podatności: bezpiecznik na stronicowanie
RETRY_STATUSES = {429, 500, 502, 503, 504}


class OsvError(Exception):
    """OSV.dev niedostępne albo zwróciło błąd mimo ponowień."""


@dataclass(frozen=True)
class Package:
    ecosystem: str
    name: str
    version: str


@dataclass(frozen=True)
class VulnRef:
    osv_id: str
    modified: datetime | None


@dataclass(frozen=True)
class VulnDetails:
    osv_id: str
    aliases: list[str]
    summary: str | None
    severity_level: str | None
    cvss_score: float | None
    cvss_vector: str | None
    # Wersje z poprawką dla każdego pakietu, którego dotyczy podatność: [{"ecosystem", "name", "fixed": […]}].
    fixed_versions: list[dict[str, Any]] = field(default_factory=list)
    published_at: datetime | None = None
    modified_at: datetime | None = None


def _timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def parse_details(raw: dict[str, Any]) -> VulnDetails:
    """Opis z OSV → to, co pokazujemy w aplikacji. Poprawki zapisujemy osobno dla każdego pakietu."""
    aliases = sorted(a for a in raw.get("aliases", []) if isinstance(a, str))
    summary = raw.get("summary") or (raw.get("details") or "").strip().split("\n")[0][:500] or None

    vector = next((s.get("score") for s in raw.get("severity", []) if s.get("type") == "CVSS_V3"), None)
    score = cvss.base_score(vector) if vector else None
    word = (raw.get("database_specific") or {}).get("severity")
    level = cvss.level_for_score(score) or cvss.level_for_word(word)

    fixed: list[dict[str, Any]] = []
    for affected in raw.get("affected", []):
        pkg = affected.get("package") or {}
        versions: list[str] = []
        for rng in affected.get("ranges", []):
            versions += [e["fixed"] for e in rng.get("events", []) if "fixed" in e and e["fixed"] not in versions]
        if pkg.get("name"):
            fixed.append({"ecosystem": pkg.get("ecosystem"), "name": pkg["name"], "fixed": versions})

    return VulnDetails(
        osv_id=raw["id"], aliases=aliases, summary=summary, severity_level=level, cvss_score=score,
        cvss_vector=vector, fixed_versions=fixed, published_at=_timestamp(raw.get("published")),
        modified_at=_timestamp(raw.get("modified")),
    )


class OsvClient:
    def __init__(self, base_url: str = DEFAULT_URL, *, timeout: float = 15.0, retries: int = 3,
                 transport: httpx.BaseTransport | None = None, sleep: Callable[[float], None] = time.sleep):
        self._http = httpx.Client(base_url=base_url, timeout=timeout, transport=transport,
                                  headers={"User-Agent": "RiskLedger (vulnerability check)"})
        self._retries, self._sleep = retries, sleep

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "OsvClient":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def _request(self, method: str, url: str, **kwargs: Any) -> Any:
        last_error = ""
        for attempt in range(self._retries):
            if attempt:
                self._sleep(2 ** (attempt - 1))   # 1 s, 2 s, …
            try:
                response = self._http.request(method, url, **kwargs)
            except httpx.TransportError as exc:
                last_error = f"brak połączenia z OSV.dev ({type(exc).__name__})"
                continue
            if response.status_code in RETRY_STATUSES:
                last_error = f"OSV.dev odpowiedziało {response.status_code}"
                continue
            if response.status_code >= 400:
                raise OsvError(f"OSV.dev odrzuciło zapytanie ({response.status_code})")
            return response.json()
        raise OsvError(last_error or "OSV.dev nie odpowiada")

    def query(self, packages: Sequence[Package]) -> list[list[VulnRef]]:
        """Dla każdego pakietu (w tej samej kolejności) – lista znanych podatności tej wersji."""
        results: list[list[VulnRef]] = [[] for _ in packages]
        for start in range(0, len(packages), BATCH_SIZE):
            chunk = list(enumerate(packages[start:start + BATCH_SIZE], start=start))
            pending = {index: None for index, _ in chunk}   # indeks → token kolejnej strony
            for _ in range(MAX_PAGES):
                queries = [
                    {"package": {"ecosystem": packages[i].ecosystem, "name": packages[i].name},
                     "version": packages[i].version, **({"page_token": token} if token else {})}
                    for i, token in pending.items()
                ]
                body = self._request("POST", "/v1/querybatch", json={"queries": queries})
                next_pending = {}
                results_page = body.get("results", [])
                if len(results_page) != len(pending):
                    raise OsvError("OSV.dev zwróciło inną liczbę wyników niż zapytań")
                for index, result in zip(pending, results_page, strict=True):
                    results[index] += [VulnRef(v["id"], _timestamp(v.get("modified"))) for v in result.get("vulns", [])]
                    if result.get("next_page_token"):
                        next_pending[index] = result["next_page_token"]
                if not next_pending:
                    break
                pending = next_pending
        return results

    def details(self, osv_id: str) -> dict[str, Any]:
        return self._request("GET", f"/v1/vulns/{osv_id}")


def fixed_for(fixed_versions: list[dict[str, Any]], ecosystem: str, name: str) -> list[str]:
    """Wersje z poprawką dla konkretnego pakietu (nazwy pakietów PyPI porównujemy bez wielkości liter)."""
    found: list[str] = []
    for entry in fixed_versions or []:
        if entry.get("ecosystem") == ecosystem and str(entry.get("name", "")).lower() == name.lower():
            found += [v for v in entry.get("fixed", []) if v not in found]
    return found
