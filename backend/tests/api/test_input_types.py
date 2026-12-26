"""Typy danych na wejściu API: w polach liczbowych tekst i (w skalach) ułamek są odrzucane z kodem 422."""
import pytest

from app.models import Role
from tests.conftest import headers_for

ASSESSMENT = {"likelihood": 3, "impact": 3, "residual_likelihood": 1, "residual_impact": 1}
ASSET = {"name": "Baza klientów", "asset_type": "information", "confidentiality": 3, "integrity": 2, "availability": 1}
FAIR = {"frequency_min": 0.5, "frequency_most_likely": 2, "frequency_max": 6,
        "loss_min": 10_000, "loss_most_likely": 50_000, "loss_max": 400_000,
        "rationale": "Trzy incydenty w branży w ostatnim roku"}
CIA_FIELDS = ["confidentiality", "integrity", "availability"]
FAIR_FIELDS = [name for name in FAIR if name != "rationale"]

# Wartości, które nie są liczbą całkowitą. Dwie ostatnie Pydantic w trybie łagodnym zamienia na 3 i 1.
lax = pytest.mark.xfail(strict=True, reason="Pydantic lax mode: wymaga trybu strict w schematach")
not_an_integer = pytest.mark.parametrize("value", [
    pytest.param("trzy", id="tekst"),
    pytest.param(3.5, id="ulamek"),
    pytest.param("3", id="tekst-z-liczba", marks=lax),
    pytest.param(True, id="true", marks=lax),
])


@pytest.fixture
def rm(make_user):
    return headers_for(make_user(Role.RISK_MANAGER))


@pytest.fixture
def asset_id(client, rm) -> int:
    r = client.post("/api/v1/assets", json=ASSET, headers=rm)
    assert r.status_code == 201, r.text
    return r.json()["id"]


@pytest.fixture
def risk_url(client, make_user, rm, asset_id) -> str:
    threat = client.post("/api/v1/threats", json={"name": "Ransomware", "source": "human_deliberate"}, headers=rm).json()
    owner = make_user(Role.EMPLOYEE)
    r = client.post("/api/v1/risks", json={
        "asset_id": asset_id, "threat_id": threat["id"], "risk_owner_id": owner.id,
        "assessment": {"likelihood": 3, "impact": 3},
    }, headers=rm)
    assert r.status_code == 201, r.text
    url = f"/api/v1/risks/{r.json()['id']}"
    # Ocenę szczątkową wolno podać dopiero po wyborze strategii przez właściciela ryzyka.
    r = client.post(f"{url}/treatment", json={"treatment": "mitigate"}, headers=headers_for(owner))
    assert r.status_code == 200, r.text
    return url


def assert_rejected(response, field: str) -> None:
    """422 właśnie z powodu tego pola, a nie innego błędu w żądaniu."""
    assert response.status_code == 422, response.text
    assert [error["loc"] for error in response.json()["detail"]] == [["body", field]]


@not_an_integer
@pytest.mark.parametrize("field", list(ASSESSMENT))
def test_ocena_ryzyka_wymaga_liczb_calkowitych(client, rm, risk_url, field, value):
    assert_rejected(client.post(f"{risk_url}/assessments", json={**ASSESSMENT, field: value}, headers=rm), field)


@not_an_integer
@pytest.mark.parametrize("field", CIA_FIELDS)
def test_nowe_aktywo_wymaga_calkowitych_ocen_cia(client, rm, field, value):
    assert_rejected(client.post("/api/v1/assets", json={**ASSET, field: value}, headers=rm), field)


@not_an_integer
@pytest.mark.parametrize("field", CIA_FIELDS)
def test_edycja_aktywa_wymaga_calkowitych_ocen_cia(client, rm, asset_id, field, value):
    assert_rejected(client.patch(f"/api/v1/assets/{asset_id}", json={field: value}, headers=rm), field)


@pytest.mark.parametrize("field", FAIR_FIELDS)
def test_analiza_fair_odrzuca_tekst(client, rm, risk_url, field):
    assert_rejected(client.post(f"{risk_url}/fair", json={**FAIR, field: "trzy"}, headers=rm), field)


def test_poprawne_liczby_sa_przyjmowane(client, rm, risk_url):
    # Punkt odniesienia dla odmów powyżej. W FAIR ułamek jest poprawny (3,5 zdarzenia na rok to zwykły szacunek).
    assert client.post(f"{risk_url}/assessments", json=ASSESSMENT, headers=rm).status_code == 201
    r = client.post(f"{risk_url}/fair", json={**FAIR, "frequency_most_likely": 3.5}, headers=rm)
    assert r.status_code == 201, r.text
    assert r.json()["frequency_most_likely"] == 3.5
