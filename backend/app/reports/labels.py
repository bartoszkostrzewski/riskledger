"""Polskie nazwy wartości w raportach – te same co w interfejsie (frontend/src/shared/lib/labels.ts)."""

ROLE = {"admin": "Administrator", "risk_manager": "Risk Manager", "employee": "Pracownik", "board": "Zarząd",
        "auditor": "Audytor"}
LEVEL = {"low": "Niskie", "medium": "Średnie", "high": "Wysokie", "critical": "Krytyczne"}
RISK_STATUS = {"identified": "Zidentyfikowane", "assessed": "Oszacowane", "treating": "W postępowaniu",
               "accepted": "Zaakceptowane", "closed": "Zamknięte"}
TREATMENT = {"mitigate": "Redukcja", "accept": "Akceptacja", "transfer": "Transfer", "avoid": "Unikanie"}
PLAN_STATUS = {"assigned": "Przypisane", "in_progress": "W realizacji", "submitted": "Zgłoszone do weryfikacji",
               "verified": "Zweryfikowane", "rejected": "Odrzucone – do poprawy", "cancelled": "Anulowane"}
CLOSE_REASON = {"no_longer_exists": "Przestało istnieć", "reduced": "Zredukowane", "accepted": "Zaakceptowane"}
ACCEPTANCE_STATUS = {"pending": "Czeka na decyzję zarządu", "rejected": "Odrzucona", "valid": "Ważna",
                     "review_required": "Do przeglądu", "expired": "Wygasła", "revoked": "Cofnięta",
                     "superseded": "Zastąpiona"}
SOA_STATUS = {"draft": "Wersja robocza", "pending": "Czeka na zatwierdzenie", "approved": "Zatwierdzona",
              "rejected": "Odrzucona"}
IMPLEMENTATION = {"implemented": "Wdrożona", "partially_implemented": "Wdrożona częściowo", "planned": "Planowana",
                  "not_implemented": "Niewdrożona"}
ANNEX_A_THEME = {"Organizational": "A.5 Organizacyjne", "People": "A.6 Ludzie", "Physical": "A.7 Fizyczne",
                 "Technological": "A.8 Technologiczne"}


def label(mapping: dict[str, str], value: object) -> str:
    """Nazwa wartości enumu (albo zwykłego tekstu); brak wartości → myślnik, nieznana → sama wartość."""
    if value is None:
        return "—"
    key = getattr(value, "value", value)
    return mapping.get(key, str(key))


def key(value: object) -> str:
    """Surowa wartość (np. do nazwy klasy CSS) – enum albo zwykły tekst."""
    return str(getattr(value, "value", value))
