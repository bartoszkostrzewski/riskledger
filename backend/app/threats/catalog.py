"""Startowy katalog zagrożeń, wzorowany na przykładach z ISO/IEC 27005 (Annex A).

Wgrywany komendą `python -m app.cli seed-threats`. Kody są kluczem: ponowne uruchomienie
pomija zagrożenia, które już są w bazie, więc nie nadpisuje zmian wprowadzonych przez użytkowników.
"""
from app.threats.models import ThreatSource

D, A, T, E = (
    ThreatSource.HUMAN_DELIBERATE,
    ThreatSource.HUMAN_ACCIDENTAL,
    ThreatSource.TECHNICAL,
    ThreatSource.ENVIRONMENTAL,
)

THREATS: list[dict] = [
    # Działania celowe
    {"code": "TH-01", "source": D, "name": "Ransomware",
     "description": "Złośliwe oprogramowanie szyfrujące dane i żądające okupu."},
    {"code": "TH-02", "source": D, "name": "Phishing i socjotechnika",
     "description": "Wyłudzenie danych logowania lub skłonienie pracownika do szkodliwego działania."},
    {"code": "TH-03", "source": D, "name": "Nieautoryzowany dostęp do systemu",
     "description": "Włamanie lub użycie przejętych poświadczeń."},
    {"code": "TH-04", "source": D, "name": "Kradzież sprzętu lub nośników",
     "description": "Utrata laptopa, telefonu lub nośnika z danymi."},
    {"code": "TH-05", "source": D, "name": "Atak odmowy usługi (DoS/DDoS)",
     "description": "Przeciążenie usługi uniemożliwiające korzystanie z niej."},
    {"code": "TH-06", "source": D, "name": "Nadużycie uprawnień przez pracownika",
     "description": "Celowe działanie osoby z wewnątrz organizacji (insider)."},
    {"code": "TH-07", "source": D, "name": "Wykorzystanie podatności oprogramowania",
     "description": "Atak na niezałataną podatność (CVE) w systemie lub bibliotece."},
    {"code": "TH-08", "source": D, "name": "Podsłuch transmisji danych",
     "description": "Przechwycenie niezaszyfrowanej komunikacji sieciowej."},
    # Błędy ludzkie
    {"code": "TH-09", "source": A, "name": "Błąd użytkownika",
     "description": "Przypadkowe usunięcie lub modyfikacja danych."},
    {"code": "TH-10", "source": A, "name": "Błąd konfiguracji",
     "description": "Niewłaściwa konfiguracja systemu, np. publicznie dostępny zasób."},
    {"code": "TH-11", "source": A, "name": "Wysłanie danych do niewłaściwego odbiorcy",
     "description": "Przypadkowe ujawnienie informacji, np. e-mail do złej osoby."},
    {"code": "TH-12", "source": A, "name": "Utrata kluczowego pracownika",
     "description": "Odejście lub niedostępność osoby z unikalną wiedzą."},
    # Zagrożenia techniczne
    {"code": "TH-13", "source": T, "name": "Awaria sprzętu",
     "description": "Uszkodzenie serwera, dysku lub urządzenia sieciowego."},
    {"code": "TH-14", "source": T, "name": "Awaria oprogramowania",
     "description": "Błąd w aplikacji powodujący niedostępność lub uszkodzenie danych."},
    {"code": "TH-15", "source": T, "name": "Utrata łączności sieciowej",
     "description": "Awaria łącza internetowego lub sieci lokalnej."},
    {"code": "TH-16", "source": T, "name": "Awaria dostawcy usług chmurowych",
     "description": "Niedostępność usługi zewnętrznej (SaaS, IaaS)."},
    # Zagrożenia środowiskowe
    {"code": "TH-17", "source": E, "name": "Pożar",
     "description": "Pożar w budynku lub serwerowni."},
    {"code": "TH-18", "source": E, "name": "Zalanie",
     "description": "Zalanie pomieszczeń przez awarię instalacji lub powódź."},
    {"code": "TH-19", "source": E, "name": "Awaria zasilania",
     "description": "Przerwa lub skoki napięcia w zasilaniu."},
    {"code": "TH-20", "source": E, "name": "Awaria klimatyzacji",
     "description": "Przegrzanie urządzeń w serwerowni."},
]
