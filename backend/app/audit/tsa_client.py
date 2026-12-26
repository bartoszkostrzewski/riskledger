"""Klient HTTP urzędu znacznika czasu (RFC 3161 przez HTTP, RFC 3161 §3.4): zapytanie DER → odpowiedź DER.

Do TSA wysyłamy wyłącznie skrót łańcucha (w zapytaniu zbudowanym przez audit/timestamp.py) – żadnej treści
dziennika ani danych organizacji. Błędy sieci i przeciążenia ponawiamy z rosnącym odstępem, jak w kliencie OSV.
"""
import time
from collections.abc import Callable

import httpx

REQUEST_TYPE = "application/timestamp-query"
RESPONSE_TYPE = "application/timestamp-reply"
RETRY_STATUSES = {429, 500, 502, 503, 504}


class TsaUnavailable(Exception):
    """TSA nie odpowiedział poprawnie mimo ponowień (sieć, przeciążenie, błąd HTTP)."""


class TsaClient:
    def __init__(self, url: str, *, timeout: float = 15.0, retries: int = 3,
                 transport: httpx.BaseTransport | None = None, sleep: Callable[[float], None] = time.sleep):
        self._url = url
        self._http = httpx.Client(timeout=timeout, transport=transport,
                                  headers={"User-Agent": "RiskLedger (audit log timestamp)"})
        self._retries, self._sleep = retries, sleep

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "TsaClient":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def timestamp(self, request: bytes) -> bytes:
        """Wysyła TimeStampReq i zwraca surową odpowiedź (jej treść sprawdza audit/timestamp.py)."""
        last_error = ""
        for attempt in range(self._retries):
            if attempt:
                self._sleep(2 ** (attempt - 1))   # 1 s, 2 s, …
            try:
                response = self._http.post(self._url, content=request, headers={"Content-Type": REQUEST_TYPE})
            except httpx.TransportError as exc:
                last_error = f"brak połączenia z TSA ({type(exc).__name__})"
                continue
            if response.status_code in RETRY_STATUSES:
                last_error = f"TSA odpowiedział {response.status_code}"
                continue
            if response.status_code >= 400:
                raise TsaUnavailable(f"TSA odrzucił zapytanie ({response.status_code})")
            if RESPONSE_TYPE not in response.headers.get("content-type", ""):
                raise TsaUnavailable(f"TSA zwrócił {response.headers.get('content-type') or 'brak typu'} "
                                     f"zamiast {RESPONSE_TYPE}")
            return response.content
        raise TsaUnavailable(last_error or "TSA nie odpowiada")
