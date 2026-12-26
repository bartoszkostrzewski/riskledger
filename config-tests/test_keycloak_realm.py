"""Ustawienia bezpieczeństwa realmu Keycloaka w pliku importu (keycloak/realm-riskledger.json)."""
import json
from pathlib import Path

import pytest

REALM_FILE = Path(__file__).resolve().parents[1] / "keycloak" / "realm-riskledger.json"


@pytest.fixture(scope="module")
def realm() -> dict:
    return json.loads(REALM_FILE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def frontend_client(realm) -> dict:
    [client] = [c for c in realm["clients"] if c["clientId"] == "riskledger-frontend"]
    return client


@pytest.mark.parametrize(("setting", "expected"), [
    ("publicClient", True),
    ("standardFlowEnabled", True),
    ("implicitFlowEnabled", False),
    ("directAccessGrantsEnabled", False),
])
def test_klient_aplikacji_loguje_tylko_kodem_autoryzacyjnym(frontend_client, setting, expected):
    assert frontend_client[setting] is expected


def test_klient_aplikacji_wymaga_pkce_s256(frontend_client):
    assert frontend_client["attributes"]["pkce.code.challenge.method"] == "S256"


@pytest.mark.parametrize("rule", ["length(12)", "notUsername", "notEmail", "passwordHistory(3)"])
def test_polityka_hasel(realm, rule):
    # Keycloak łączy reguły słowem „and”; w pliku importu nie wszystkie muszą mieć nawias.
    rules = [part.strip() for part in realm["passwordPolicy"].split(" and ")]
    assert rule in rules


@pytest.mark.parametrize(("setting", "expected"), [
    ("bruteForceProtected", True),
    ("failureFactor", 10),
    ("permanentLockout", False),
    # Blokada jest czasowa i rośnie: każda kolejna wydłuża się o waitIncrementSeconds = 60,
    # aż do maksimum 15 minut (maxFailureWaitSeconds = 900).
    ("waitIncrementSeconds", 60),
    ("maxFailureWaitSeconds", 900),
])
def test_blokada_po_nieudanych_logowaniach(realm, setting, expected):
    assert realm[setting] == expected


def test_token_dostepowy_wazny_5_minut(realm):
    assert realm["accessTokenLifespan"] == 300
