"""Usługi środowiska produkcyjnego (docker-compose.prod.yml): restart, kontrola stanu, kolejność startu."""
import re
from pathlib import Path

import pytest
import yaml

COMPOSE_FILE = Path(__file__).resolve().parents[1] / "docker-compose.prod.yml"
SERVICES = ["proxy", "backend", "keycloak", "db", "osv_sync", "audit_checkpoint"]


@pytest.fixture(scope="module")
def services() -> dict[str, dict]:
    return yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))["services"]


def default_of(value: str) -> str:
    """Wartość domyślna z zapisu ${ZMIENNA:-domyślna}."""
    match = re.fullmatch(r"\$\{\w+:-(.*)\}", value)
    return match.group(1) if match else value


def test_dokladnie_te_uslugi(services):
    assert sorted(services) == sorted(SERVICES)


@pytest.mark.parametrize("name", SERVICES)
def test_usluga_wstaje_po_awarii(services, name):
    assert services[name].get("restart") == "unless-stopped"


@pytest.mark.parametrize("name", ["db", "keycloak"])
def test_usluga_ma_kontrole_stanu(services, name):
    assert services[name].get("healthcheck", {}).get("test")


@pytest.mark.parametrize(("name", "dependency"), [
    ("backend", "db"),
    ("backend", "keycloak"),   # klucze do sprawdzania tokenów
    ("osv_sync", "db"),
    ("audit_checkpoint", "db"),
    ("keycloak", "db"),
    ("proxy", "keycloak"),
])
def test_usluga_czeka_na_gotowosc_zaleznosci(services, name, dependency):
    assert services[name]["depends_on"][dependency]["condition"] == "service_healthy"


def test_kazda_zadeklarowana_zaleznosc_od_db_i_keycloaka_czeka_na_gotowosc(services):
    # Także dla usług dodanych w przyszłości; krótki zapis depends_on (lista) nie czeka na gotowość.
    not_waiting = []
    for name, service in services.items():
        depends_on = service.get("depends_on", {})
        for dependency in {"db", "keycloak"} & set(depends_on):
            if not isinstance(depends_on, dict) or depends_on[dependency].get("condition") != "service_healthy":
                not_waiting.append(f"{name} → {dependency}")
    assert not_waiting == []


@pytest.mark.parametrize(("variable", "expected"), [
    ("AUDIT_CHECKPOINT_ENABLED", "true"),
    ("AUDIT_CHECKPOINT_INTERVAL_HOURS", "24"),
])
def test_punkt_kontrolny_dziennika_domyslnie_raz_na_dobe(services, variable, expected):
    assert default_of(str(services["audit_checkpoint"]["environment"][variable])) == expected
