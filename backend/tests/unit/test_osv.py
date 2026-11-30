"""CVSS v3 i klient OSV.dev (httpx.MockTransport – bez sieci)."""
import json

import httpx
import pytest

from app.assets import cvss
from app.assets.osv import OsvClient, OsvError, Package, fixed_for, parse_details


# Wartości referencyjne z kalkulatora FIRST CVSS v3.1.
@pytest.mark.parametrize("vector, score, level", [
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", 9.8, "critical"),
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H", 10.0, "critical"),
    ("CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N", 6.5, "medium"),
    ("CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H", 7.8, "high"),
    ("CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N", 3.1, "low"),
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N", 6.1, "medium"),     # typowy XSS
    ("CVSS:3.0/AV:N/AC:L/PR:H/UI:N/S:C/C:H/I:H/A:H", 9.1, "critical"),     # PR:H przy zmianie zakresu
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N", 0.0, None),          # brak wpływu
])
def test_cvss_base_score(vector, score, level):
    assert cvss.base_score(vector) == score
    assert cvss.level_for_score(cvss.base_score(vector)) == level


@pytest.mark.parametrize("vector", [
    "AV:N/AC:L/Au:N/C:P/I:P/A:P",                          # CVSS v2
    "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N",
    "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H",            # brak A
    "CVSS:3.1/AV:X/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",        # zła wartość
    "",
])
def test_cvss_rejects_other_formats(vector):
    assert cvss.base_score(vector) is None


def test_severity_words():
    assert [cvss.level_for_word(w) for w in ("MODERATE", "high", "", None, "unknown")] == ["medium", "high", None, None, None]


RAW = {
    "id": "GHSA-1", "aliases": ["PYSEC-1", "CVE-2026-1"], "details": "Pierwsza linia\nreszta", "modified": "2026-10-01T00:00:00Z",
    "severity": [{"type": "CVSS_V4", "score": "CVSS:4.0/…"}],
    "database_specific": {"severity": "MODERATE"},
    "affected": [
        {"package": {"ecosystem": "PyPI", "name": "Django"}, "ranges": [{"events": [{"introduced": "4.0"}, {"fixed": "4.2.8"}]},
                                                                         {"events": [{"introduced": "5.0"}, {"fixed": "5.0.1"}]}]},
        {"package": {"ecosystem": "npm", "name": "django"}, "ranges": [{"events": [{"fixed": "1.0.0"}]}]},
    ],
}


def test_parse_details_and_fixed_versions_per_package():
    d = parse_details(RAW)
    assert d.aliases == ["CVE-2026-1", "PYSEC-1"] and d.summary == "Pierwsza linia"
    assert d.severity_level == "medium" and d.cvss_score is None   # wektor v4 pominięty, poziom ze słowa
    assert fixed_for(d.fixed_versions, "PyPI", "django") == ["4.2.8", "5.0.1"]   # nazwa PyPI bez wielkości liter
    assert fixed_for(d.fixed_versions, "npm", "django") == ["1.0.0"]
    assert fixed_for(d.fixed_versions, "Maven", "django") == []


def client_with(handler, **kwargs):
    sleeps = []
    return OsvClient("https://osv.test", transport=httpx.MockTransport(handler), sleep=sleeps.append, **kwargs), sleeps


def test_query_retries_overload_then_succeeds():
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) < 3:
            return httpx.Response(503)
        body = json.loads(request.content)
        assert body["queries"][0] == {"package": {"ecosystem": "PyPI", "name": "django"}, "version": "4.2.1"}
        return httpx.Response(200, json={"results": [{"vulns": [{"id": "GHSA-1", "modified": "2026-10-01T00:00:00Z"}]}, {}]})

    client, sleeps = client_with(handler)
    refs = client.query([Package("PyPI", "django", "4.2.1"), Package("PyPI", "requests", "2.31.0")])
    assert [[r.osv_id for r in result] for result in refs] == [["GHSA-1"], []]
    assert sleeps == [1, 2] and len(calls) == 3


def test_query_follows_pages():
    def handler(request):
        query = json.loads(request.content)["queries"][0]
        if "page_token" not in query:
            return httpx.Response(200, json={"results": [{"vulns": [{"id": "A"}], "next_page_token": "t2"}]})
        assert query["page_token"] == "t2"
        return httpx.Response(200, json={"results": [{"vulns": [{"id": "B"}]}]})

    client, _ = client_with(handler)
    assert [r.osv_id for r in client.query([Package("npm", "lodash", "4.17.0")])[0]] == ["A", "B"]


def test_permanent_failures():
    client, _ = client_with(lambda request: httpx.Response(400, json={"message": "zły ekosystem"}))
    with pytest.raises(OsvError, match="odrzuciło"):
        client.query([Package("PyPI", "x", "1")])

    def offline(request):
        raise httpx.ConnectError("brak sieci")

    client, sleeps = client_with(offline, retries=2)
    with pytest.raises(OsvError, match="brak połączenia"):
        client.details("GHSA-1")
    assert sleeps == [1]


def test_cache_compares_dates_with_and_without_timezone():
    """SQLite zwraca daty bez strefy – porównanie z datą z OSV (UTC) nie może rzucić wyjątku."""
    from datetime import datetime, timezone

    from app.assets.vulnerabilities import _utc
    naive, aware = datetime(2026, 5, 1, 12, 0), datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc)
    assert _utc(naive) == aware and _utc(aware) is aware
