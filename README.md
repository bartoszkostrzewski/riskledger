# RiskLedger

Aplikacja GRC do ewidencji aktywów informacyjnych i szacowania ryzyka wg **ISO/IEC 27001 / 27005**.

- **Backend:** FastAPI, SQLAlchemy 2, Pydantic v2, PostgreSQL 16, Alembic
- **Frontend:** React, TypeScript, Vite, Tailwind, Recharts
- Całość działa w Docker Compose.

## Uruchomienie (Windows + Docker Desktop)

```powershell
copy .env.example .env      # opcjonalnie, domyślne wartości działają bez tego
docker compose up -d --build
```

Migracje bazy uruchamiają się automatycznie przy starcie kontenera `backend`.

- Swagger UI: http://localhost:8000/docs
- Healthcheck: http://localhost:8000/health
- Frontend: http://localhost:5173
- Keycloak (logowanie): http://localhost:8080 – konsola administracyjna `admin` / `KEYCLOAK_ADMIN_PASSWORD`
  (w developmencie domyślnie `keycloak_dev_admin`; poza developmentem ustaw własne w `.env`)

## Logowanie (Keycloak)

Tożsamość potwierdza **Keycloak** (OIDC, Authorization Code + PKCE), a **role i uprawnienia są w aplikacji**
(wnioski o role, zarząd, RBAC – bez zmian). Realm `riskledger` importuje się z `keycloak/realm-riskledger.json`
przy pierwszym starcie: tokeny dostępowe na 5 minut odnawiane w tle, blokada po 10 nieudanych próbach,
hasło min. 12 znaków, zdarzenia logowania zapisywane w Keycloaku.

- Konta **zakłada administrator w aplikacji** – nie powstają same przy logowaniu. Przy pierwszym logowaniu
  konto Keycloaka wiąże się z kontem aplikacji po zweryfikowanym e-mailu (`users.external_id`); wiązanie trafia do audit logu.
- **Administrator** musi logować się z drugim składnikiem (kod TOTP z aplikacji w telefonie). Backend sprawdza to
  w tokenie (claim `amr`), więc bez kodu administrator nie dostanie się do API.
- Token jest tylko w pamięci przeglądarki; po odświeżeniu strony sesję przywraca ciche logowanie w Keycloaku.

### Pierwsze konta

Po starcie baza nie ma żadnych kont. Utwórz pierwszego administratora i pierwszego członka zarządu
(to on zatwierdza wnioski o role uprzywilejowane). Hasło, o które pytają, służy tylko trybowi awaryjnemu `local`:

```powershell
docker compose exec backend python -m app.cli create-admin --email admin@firma.pl --name "Imię Nazwisko"
docker compose exec backend python -m app.cli create-board-member --email prezes@firma.pl --name "Imię Nazwisko"
```

Następnie załóż tym osobom konta w Keycloaku (to samo po każdym nowym koncie w aplikacji):

```powershell
docker compose exec backend python -m app.cli keycloak-provision --dry-run   # podgląd
docker compose exec backend python -m app.cli keycloak-provision
```

Polecenie wypisze **hasła tymczasowe** (przekaż je bezpiecznym kanałem). Przy pierwszym logowaniu Keycloak
każe ustawić własne hasło, a administratorowi także skonfigurować TOTP (np. Google Authenticator, Aegis,
1Password). Zaraz po konfiguracji TOTP administrator loguje się **jeszcze raz**, tym razem z kodem – dopiero to
logowanie spełnia wymóg drugiego składnika.

Kolejne konta zakłada admin w aplikacji (bez hasła), a potem uruchamia `keycloak-provision`. Konta się nie usuwa,
tylko dezaktywuje – dezaktywacja w aplikacji działa od razu, także przy ważnym tokenie Keycloaka.

W Swaggerze **Authorize** loguje przez Keycloak (klient `riskledger-frontend`, PKCE).

### Tryb awaryjny: hasła w aplikacji

`AUTH_MODE=local` (w `.env`) wraca do logowania hasłem w aplikacji: `POST /api/v1/auth/login`, token na 8 godzin
(`ACCESS_TOKEN_EXPIRE_MINUTES`), wymuszona zmiana hasła po resecie i blokada po nieudanych próbach. Na tym trybie
działają też testy, więc nie potrzebują Keycloaka. Poza developmentem ustaw własny `JWT_SECRET` w `.env`.
W trybie `oidc` (domyślnym w compose) logowanie hasłem i zmiana hasła w aplikacji są wyłączone. Reset działa przez
Keycloaka: administrator klika „Resetuj hasło” na liście kont i dostaje hasło tymczasowe (pokazywane raz), a przy
zgubionym telefonie może też usunąć TOTP. Keycloak wymusza zmianę hasła przy następnym logowaniu.

Backend i proxy czekają na gotowość Keycloaka, więc gdy Keycloak nie działa, po ustawieniu `AUTH_MODE=local`
uruchom tryb awaryjny z pominięciem zależności:

```powershell
docker compose -f docker-compose.prod.yml up -d --no-deps db backend proxy
```

## Role

Jedna rola na konto.

| Rola | Zakres |
|---|---|
| `admin` | Konta i dostęp. **Bez** dostępu do aktywów, zagrożeń, ryzyk i audit logu |
| `risk_manager` | Aktywa (także archiwum i zmiana właściciela), katalog zagrożeń, ocena ryzyka, właściciel ryzyka, plany mitygacji i weryfikacja ich wykonania |
| `employee` | Odczyt aktywów i zagrożeń, rejestracja i edycja własnych aktywów, zgłaszanie ryzyk na nich; jako właściciel ryzyka wybór strategii, jako wykonawca realizacja zadań |
| `board` | Odczyt danych biznesowych, decyzje (m.in. wnioski o role); może być właścicielem ryzyka |
| `auditor` | Odczyt wszystkiego, jako jedyny czyta pełny audit log; niczego nie zmienia |

- Rolę `employee` admin nadaje od razu. `admin`, `risk_manager`, `board` i `auditor` tylko przez **wniosek**
  (`POST /api/v1/role-requests`), który zatwierdza członek zarządu inny niż osoba, której dotyczy.
  Jednoosobowy zarząd może zatwierdzić wniosek o sobie tylko jako jawny, oznaczony wyjątek governance.
  Wyłączone konto z taką rolą wraca jako `employee`, a rolę nadaje ponownie wniosek.
- Właściciel aktywa, właściciel ryzyka i wykonawca zadania to relacje z obiektami, a nie role.
  `admin` i `auditor` nie mogą ich mieć. Zmiana roli albo dezaktywacja konta, która zostawiłaby takie
  obiekty bez uprawnionego właściciela, kończy się błędem 409 z listą do przepisania.
- Zalecane są co najmniej dwa konta Risk Managera i najwyżej dwa konta administratora.

**Awaryjne odzyskanie dostępu:** `python -m app.cli create-admin` wymaga dostępu do serwera i zostawia wpis
w audit logu. **Ograniczenie:** osoba z uprawnieniami superusera bazy danych może obejść kontrole aplikacji.

**Audit log jest tylko do dopisywania także w bazie:** trigger w PostgreSQL odrzuca `UPDATE`, `DELETE`
i `TRUNCATE` na tabeli `audit_log`, a konta z wpisami w dzienniku nie da się usunąć. Superuser bazy może
trigger wyłączyć, ale taką ingerencję wykrywają trzy niezależne zabezpieczenia:

1. **Łańcuch hashy.** Każdy wpis zawiera hash poprzedniego.
   - Wersja 1 (starsze wpisy): SHA-256 bez sekretu. Po zmianie wpisu da się przeliczyć cały dalszy łańcuch.
   - **Wersja 2** (nowe wpisy): **HMAC-SHA-256 kluczem K** (`AUDIT_HMAC_KEY`), trzymanym tylko w zmiennych
     środowiskowych serwera, nigdy w bazie. Kto ma dostęp wyłącznie do bazy, nie policzy poprawnego hasha.
   - Starych wpisów nie przelicza się na nową wersję (przepisanie historii przeczyłoby celowi dziennika). Wpis
     w wersji 1 po wpisie w wersji 2 to błąd „obniżenie wersji algorytmu”.
2. **Codzienne punkty kontrolne ze znacznikiem czasu RFC 3161** (usługa `audit_checkpoint`). Raz na
   `AUDIT_CHECKPOINT_INTERVAL_HOURS` godzin zapisuje stan łańcucha (ostatni wpis, jego hash, liczba wpisów)
   i pobiera dla niego znacznik czasu z zewnętrznego urzędu (`TSA_URL`, domyślnie FreeTSA). Do urzędu trafia
   wyłącznie skrót SHA-256 treści punktu. Punkt ląduje w trzech miejscach:
   - w tabeli `audit_checkpoints` (tylko do dopisywania, jak `audit_log`);
   - w plikach `checkpoint-<data>-<id>.json` i `.tsr` na osobnym wolumenie (`audit-checkpoints`,
     w kontenerze `/var/lib/riskledger/checkpoints`). **Kopiuj ten katalog regularnie poza serwer**;
   - jako wpis `audit_checkpoint_created` w dzienniku (autor „system”).

   Niedostępny urząd nie blokuje aplikacji: punkt zapisuje się ze statusem `tsa_failed` i przyczyną, a następny
   przebieg próbuje znowu. Przy uszkodzonym łańcuchu punkt nie powstaje. Punkt na żądanie:
   `docker compose exec backend python -m app.cli audit-checkpoint --timestamp`.
3. **Checkpoint audytora** spoza systemu (zapamiętany w przeglądarce audytora, plik JSON, raport PDF):
   `docker compose exec backend python -m app.cli audit-checkpoint` albo przycisk w panelu audytora.

**Weryfikacja** (`GET /api/v1/audit-log/verify`, karta „Integralność audit logu” w panelu audytora) sprawdza
łańcuch, każdy punkt kontrolny z bazy, każdy plik punktu poza bazą i opcjonalny checkpoint audytora
(`?checkpoint_entry_id=...&checkpoint_hash=...`). Wykrywa:
- zmianę wpisu sprzed punktu, także gdy ktoś przeliczył łańcuch kluczem K: hash wpisu różni się od zapisanego
  w punkcie;
- usunięcie wpisów po punkcie: znika wpis `audit_checkpoint_created`, a wiersz punktu zostaje;
- podmieniony token TSA;
- usunięcie wierszy albo całej tabeli punktów: zostają pliki `.json`/`.tsr`, których w bazie już nie ma;
- przeliczenie wpisów po punkcie bez klucza K jako wersji 1: punkt zapisuje (w treści podpisanej przez TSA)
  wersję, w której od tej chwili powstają wpisy, i żaden późniejszy wpis nie może mieć niższej.

Każda weryfikacja zostaje w dzienniku jako `integrity_verified`, z wynikiem dla łańcucha i punktów.

**Niezależne sprawdzenie tokenu** (bez aplikacji): pobierz w panelu audytora pliki `.json` i `.tsr` punktu
(albo weź je z kopii katalogu) i uruchom:

```powershell
openssl ts -verify -data checkpoint.json -in checkpoint.tsr -CAfile deploy\tsa\tsa-ca.pem
```

`Verification: OK` oznacza, że urząd potwierdził dokładnie tę treść punktu w czasie zapisanym w tokenie
(`openssl ts -reply -in checkpoint.tsr -text`).

**Ograniczenia:**
- Wpisy dopisane po ostatnim punkcie kontrolnym chroni łańcuch (z kluczem K) i granica wersji z punktu, ale
  nie znacznik czasu – ten obejmie je dopiero kolejny punkt (przy ustawieniach domyślnych najwyżej po dobie).
  Jeśli ktoś usunie końcówkę dziennika razem ze wszystkimi plikami punktów, wykryje to dopiero checkpoint
  audytora albo kopia katalogu punktów spoza serwera.
- Dziennik sprzed wdrożenia HMAC: do pierwszego punktu kontrolnego po wdrożeniu wpisy w wersji 1 można
  przeliczyć bez klucza. Po wdrożeniu utwórz od razu punkt na żądanie (`audit-checkpoint --timestamp`).
- Klucz K musi znać backend, który zapisuje wpisy. Kto przejmie serwer aplikacji razem ze zmiennymi
  środowiskowymi, a nie tylko bazę, może przeliczyć łańcuch. Wtedy zmianę wpisów sprzed punktu nadal wykryją
  punkty kontrolne z tokenem TSA i ich pliki.
- Certyfikaty urzędu do sprawdzania tokenów leżą w `deploy/tsa/tsa-ca.pem` (zobacz [deploy/tsa/README.md](deploy/tsa/README.md)).
  Bez nich punkty zapisują się jako `tsa_failed`.

**Log techniczny** (`docker compose logs backend`) to JSON z samymi metadanymi: metoda, szablon ścieżki, status,
czas, id użytkownika i id żądania (nagłówek `X-Request-ID`). Nie zawiera treści żądań, query stringów, haseł,
tokenów ani e-maili. Zdarzenia bezpieczeństwa (`logger: app.security`): `login_failed`, `unauthorized`,
`access_denied`, `account_locked`, `login_during_lock`, `admin_limit_exceeded`.

## Praca na co dzień

```powershell
docker compose logs -f backend                # logi
docker compose exec backend pytest            # testy (SQLite)
docker compose exec backend pytest -m postgres # testy na Postgresie (osobna, tymczasowa baza)
docker compose exec backend alembic revision --autogenerate -m "opis"   # migracja po zmianie modeli
docker compose exec backend alembic upgrade head
docker compose exec backend alembic downgrade -1
docker compose exec backend alembic check     # czy modele i migracje są zgodne
docker compose exec backend ruff check .      # lint Pythona (błędy i problemy bezpieczeństwa)
docker compose exec frontend npm test         # testy frontendu (Vitest + Testing Library, API podmienione)
docker compose exec frontend npm run lint     # ESLint: TypeScript, hooki Reacta, dostępność (jsx-a11y)
docker compose exec frontend npm run typecheck
```

Po zmianie `frontend/package.json` przebuduj kontener frontendu z nowymi zależnościami:
`docker compose up -d --build -V frontend` (`-V` odtwarza wolumen z `node_modules`).

Kod z `backend/` jest montowany w kontenerze (hot reload). `--build` jest potrzebny tylko po zmianie
`requirements*.txt` lub `Dockerfile`.

## Struktura

```
backend/
  app/
    core/          ustawienia, baza, błędy domenowe
    identity/      konta, logowanie, role, wnioski o role
    permissions/   czysty silnik uprawnień: rola → odpowiedzialność → warunki
    assets/  threats/  risks/  audit/   moduły: models, schemas, router, service
    cli/           python -m app.cli (create-admin, create-board-member, seed-threats)
    models.py      rejestr wszystkich modeli (dla Alembica)
  alembic/         migracje
  tests/
    unit/          czysta logika
    api/           endpointy (SQLite w pamięci)
    authorization/ macierz uprawnień jako dane + testy generowane
    postgres/      testy na prawdziwym Postgresie: pytest -m postgres
frontend/          React + TS (panele ról, aktywa, zagrożenia, ryzyka, plany), zob. frontend/README.md
frontend/Caddyfile reverse proxy produkcyjne (HTTPS, nagłówki bezpieczeństwa)
keycloak/          realm importowany przy pierwszym starcie Keycloaka
deploy/            skrypt startowy bazy produkcyjnej (konto i baza Keycloaka)
scripts/           kopie zapasowe bazy
.github/workflows/ CI: lint, testy SQLite i PostgreSQL, migracje w obie strony, frontend
```

## Model oceny

- Aktywo: poufność, integralność, dostępność w skali **1–3**. Krytyczność = max(C, I, A) z ocen efektywnych.
- Zależności aktywów: aktywo wspierające (np. serwer, aplikacja) wskazuje aktywa podstawowe, które wspiera (np. dane).
  Jego efektywna ocena C, I i A to maksimum z własnej i ocen wspieranych aktywów, także pośrednio (serwer → aplikacja
  → dane). Własne oceny zostają zapisane; cykle są blokowane, zarchiwizowane aktywa nie przekazują ocen.
- Ryzyko: prawdopodobieństwo × skutek, oba w skali **1–5**. Wynik 1–25.
- Poziomy i apetyt na ryzyko są wersjonowane (`/api/v1/risk-settings`). Wartości początkowe: low ≤ 4, medium ≤ 9,
  high ≤ 16, critical > 16; apetyt 9 (ryzyko z wynikiem większym jest ponad apetytem). Zmianę proponuje Risk Manager,
  zatwierdza członek zarządu; każda zmiana to nowa wersja, poprzednie zostają w historii.
- Sugerowany skutek z krytyczności aktywa: 1 → 1, 2 → 3, 3 → 5 (tylko podpowiedź dla Risk Managera).
- Każda ocena trafia do historii (`risk_assessments`); ryzyko pokazuje ostatnią, nieodłączną i szczątkową,
  a ekran ryzyka – wykres trendu wyniku na tle apetytu.
- Przegląd okresowy: każda ocena ustala termin następnej. Domyślnie według poziomu ryzyka, które zostaje (szczątkowego,
  jeśli oceniono): krytyczne – 3 miesiące, wysokie – 6, średnie i niskie – 12; Risk Manager może podać własny termin.
  Ryzyka po terminie pokazuje filtr „Do przeglądu” w rejestrze (`?review_due=true`) i licznik w panelu Risk Managera.
- Strategię (redukcja, akceptacja, transfer, unikanie) proponuje Risk Manager, a wybiera właściciel ryzyka.

## Akceptacja ryzyka

- Właściciel ryzyka wybiera strategię „akceptacja” i składa akceptację z uzasadnieniem i terminem ważności. Akceptuje się
  wynik szczątkowy (bez niego – nieodłączny). W granicach apetytu decyzja właściciela obowiązuje od razu; ponad apetytem
  decyduje członek zarządu inny niż właściciel (jedyny członek zarządu – tylko jako oznaczony wyjątek governance).
- Akceptacja wraca do przeglądu, gdy ocena wzrośnie albo nowy apetyt jest niższy od zaakceptowanego wyniku; wygasa po
  terminie. Cofa ją akceptujący albo zarząd. Ryzyko ponad apetytem przechodzi do innej strategii tylko z planem.
- Zamknięcie ryzyka: „przestało istnieć” (RM), „zredukowane” (właściciel; zadania zweryfikowane, szczątkowe w apetycie),
  „zaakceptowane” (właściciel; ważna akceptacja).

## Zastępstwa

- Osoba zastępowana (albo Risk Manager) ustawia zastępstwo: zastępca, zakres (aktywa, ryzyka, zadania), daty od–do i powód.
  Zastępca musi móc pełnić przejmowane odpowiedzialności. Zastępstwo nie zmienia właścicieli, nie przechodzi dalej
  i wygasa samo; można je odwołać wcześniej.
- Decyzje zastępcy zapisują, w czyim imieniu je podjął. Rozdział obowiązków obejmuje zastępstwa.

## Ustalenia audytowe

- Audytor zgłasza ustalenie (niezgodność krytyczna lub drobna, obserwacja, możliwość doskonalenia, dobra praktyka),
  opcjonalnie powiązane z aktywem, ryzykiem i kontrolą Annex A.
- Risk Manager wyznacza działanie korygujące, odpowiedzialnego i termin; odpowiedzialny zgłasza wykonanie.
- Zamyka (albo odrzuca wykonanie) audytor **inny niż zgłaszający** – bez wyjątku. Niezgodności nie zamyka się bez działania.
- Audytor, który był właścicielem powiązanego aktywa lub ryzyka, widzi ostrzeżenie o konflikcie interesów.

## Plany mitygacji

- Zadanie wskazuje kontrolę **ISO/IEC 27001:2022 Annex A** (np. `A.8.13`, lista 93 kontroli w
  `GET /api/v1/plans/annex-a-controls`), wykonawcę i termin. „Po terminie” liczy się z daty.
- Cykl: `assigned → in_progress → submitted → verified`, a odrzucenie z uzasadnieniem: `submitted → rejected → in_progress`.
  Każde zgłoszenie wykonania to osobny wpis z dowodem; nic nie jest nadpisywane.
- Wykonanie weryfikuje Risk Manager inny niż wykonawca. Jedyny Risk Manager może zweryfikować własne
  zadanie tylko jako oznaczony wyjątek `no_independent_review`, widoczny dla audytora.

## Analiza ilościowa (FAIR)

Ocenę jakościową (P × S) można uzupełnić szacunkiem strat w złotówkach metodą FAIR (Monte Carlo):

- Risk Manager podaje szacunki trzypunktowe (minimum / najbardziej prawdopodobna / maksimum): **ile zdarzeń straty
  w roku** i **ile kosztuje jedno zdarzenie**, oraz źródło tych liczb (historia incydentów, raporty branżowe, ekspert).
- Symulacja losuje 10 000 lat (rozkład Beta-PERT dla szacunków, Poisson dla liczby zdarzeń w roku) i podaje
  średnią roczną stratę (ALE), typowy rok (mediana), zły rok (1 na 10 i 1 na 20 lat), szansę na jakąkolwiek stratę
  oraz krzywą przekroczenia strat (LEC). Ziarno losowania jest zapisywane, więc wynik da się odtworzyć.
- Każde przeliczenie zostaje w historii ryzyka i w audit logu. Panele zarządu i RM pokazują łączną ekspozycję
  (sumę ALE otwartych ryzyk – sumuje się tylko średnie, percentyli nie) i 5 największych ryzyk.

## Pakiety i podatności (OSV.dev)

- Aktywo typu **oprogramowanie** ma listę pakietów (ekosystem, nazwa, dokładna wersja, np. `PyPI django 4.2.1`).
  Prowadzi ją Risk Manager albo właściciel aktywa; każda zmiana trafia do audit logu.
- Pakiety są sprawdzane w [OSV.dev](https://osv.dev): wysyłamy wyłącznie ekosystem, nazwę i wersję. Opisy podatności
  (CVE, ważność, wersje z poprawką) są przechowywane lokalnie i pobierane ponownie tylko po zmianie w OSV.
  Ważność to wynik bazowy CVSS v3 liczony z wektora (albo ocena z bazy podatności).
- Kontener `osv_sync` sprawdza wszystkie pakiety raz na dobę (`OSV_SYNC_INTERVAL_HOURS`, wyłączenie: `OSV_ENABLED=false`);
  Risk Manager może sprawdzić aktywo od razu („Sprawdź teraz”). Błąd OSV jest widoczny przy pakiecie, a nie udaje braku podatności.
- Z podatności można zgłosić ryzyko jednym kliknięciem: formularz dostaje aktywo, zagrożenie „Wykorzystanie podatności
  oprogramowania” (TH-07) i opis podatności z identyfikatorami i wersją z poprawką.

```powershell
docker compose exec backend python -m app.jobs.osv_sync --once   # jedno sprawdzenie wszystkich pakietów
```

## Deklaracja stosowania (SoA)

- 93 kontrole **ISO/IEC 27001:2022 Annex A**: czy kontrola ma zastosowanie, uzasadnienie włączenia lub wyłączenia
  i stan wdrożenia (wdrożona, częściowo, planowana, niewdrożona). Przy każdej kontroli widać ryzyka, których plany ją wskazują.
- Risk Manager prowadzi **wersję roboczą** i wysyła ją do zatwierdzenia dopiero, gdy wszystkie pozycje są kompletne.
  Zatwierdza albo odrzuca (z uzasadnieniem) **członek zarządu inny niż autor** wersji. Audytor czyta.
- Zatwierdzona wersja dostaje numer i obowiązuje; nie da się jej zmienić. Nowa wersja robocza to kopia ostatniej
  (także odrzuconej), więc praca nie przepada. W bazie może być naraz tylko jedna wersja robocza.

## Raporty i eksport

```text
GET /api/v1/reports/risk-register.pdf   # rejestr ryzyk: podsumowanie, macierze 5×5, ponad apetytem, rejestr, plany
GET /api/v1/reports/risk-register.csv   # rejestr ryzyk, wiersz na ryzyko (do arkusza)
GET /api/v1/reports/asset-register.pdf  # rejestr aktywów: oceny CIA własne i efektywne, zależności, ryzyka
GET /api/v1/reports/asset-register.csv  # rejestr aktywów, wiersz na aktywo
GET /api/v1/reports/soa.pdf             # deklaracja stosowania (obowiązująca albo ?version_id=…, projekt oznaczony)
```

- CSV: separator średnik i BOM UTF-8 (Excel w polskich ustawieniach otwiera plik od razu w kolumnach). Wartości, które
  arkusz wykonałby jako formułę (zaczynające się od =, +, -, @), dostają na początku apostrof.

- Pobierają Risk Manager, zarząd i audytor (przyciski w panelach i na ekranie deklaracji). Raport zawiera to,
  co dana osoba widzi w aplikacji; raport audytora ma dodatkowo punkt kontrolny audit logu (ostatni wpis i hash łańcucha).
- Każde pobranie zostaje w audit logu (`report_generated`) z hashem SHA-256 pliku – ten sam hash jest w nagłówku
  `X-Content-SHA256`, więc da się sprawdzić, czy krążąca kopia nie była zmieniana.
- Raporty to szablony HTML/CSS (`backend/app/reports/templates/`) renderowane przez WeasyPrint. Treści użytkowników
  są escapowane, a renderer wczytuje tylko pliki z katalogu szablonów (bez pobierania adresów z sieci).
- Obraz backendu zawiera do tego Pango i fonty DejaVu: po aktualizacji repozytorium `docker compose up -d --build backend`.

## Wdrożenie produkcyjne

`docker-compose.prod.yml` to osobny zestaw kontenerów (projekt `riskledger`, własne wolumeny). Na zewnątrz wystawiony
jest tylko Caddy (porty 80 i 443): serwuje zbudowany frontend i kieruje `/api` do backendu, a `/idp` do Keycloaka.
Wszystko jest pod jednym adresem, więc CORS nie jest potrzebny. Baza, backend i Keycloak nie mają portów na hoście.

1. Skopiuj `.env.example` do `.env` i ustaw: `DOMAIN`, `TLS`, `POSTGRES_PASSWORD`, `KEYCLOAK_DB_PASSWORD`,
   `KEYCLOAK_ADMIN_PASSWORD`, `JWT_SECRET` i `AUDIT_HMAC_KEY` (klucz łańcucha audit logu; zapisz go też
   w bezpiecznym miejscu poza serwerem – bez niego nie sprawdzisz nowych wpisów dziennika). Każde hasło i sekret generuj osobno, np.:
   `docker run --rm python:3.12-slim python -c "import secrets; print(secrets.token_urlsafe(48))"`.
   Brak wymaganej wartości zatrzymuje start z komunikatem.
2. Uruchom:

   ```powershell
   docker compose -f docker-compose.prod.yml up -d --build
   ```

3. Załóż pierwsze konto i konta w Keycloaku (tak jak w development, z `-f docker-compose.prod.yml`):

   ```powershell
   docker compose -f docker-compose.prod.yml exec backend python -m app.cli create-admin --email admin@firma.pl --name "Imię Nazwisko"
   ```

   ```powershell
   docker compose -f docker-compose.prod.yml exec backend python -m app.cli keycloak-provision
   ```

Różnice względem development:

- **HTTPS.** `DOMAIN=localhost` + `TLS=internal` daje certyfikat z wewnętrznego CA Caddy. Przeglądarka mu nie ufa,
  dopóki nie zaimportujesz certyfikatu CA (`docker compose -f docker-compose.prod.yml cp proxy:/data/caddy/pki/authorities/local/root.crt .`).
  Dla prawdziwej domeny ustaw `TLS` na adres e-mail: Caddy pobierze certyfikat Let's Encrypt i będzie go odnawiać
  (domena musi wskazywać na serwer, a porty 80 i 443 muszą być otwarte). HTTP przekierowuje na HTTPS, włączony jest HSTS.
- **Nagłówki.** Aplikacja dostaje CSP (tylko własne skrypty), `X-Frame-Options`, `nosniff`, `Referrer-Policy`
  i `Permissions-Policy`. Odpowiedzi API nie są cache'owane.
- **Keycloak** działa w trybie `start` z bazą w PostgreSQL (osobna baza `keycloak` i osobne konto). Konsola
  administracyjna i realm `master` nie są dostępne z zewnątrz. Kontami zarządza się poleceniem `keycloak-provision`.
- **Backend** działa w obrazie bez narzędzi testowych, jako zwykły użytkownik, z dwoma procesami. Swagger i
  `/openapi.json` są wyłączone (`APP_ENV=production`).

Aktualizacja: `git pull`, a potem ponownie `docker compose -f docker-compose.prod.yml up -d --build`. Migracje
uruchamiają się same przy starcie backendu. Przed aktualizacją zrób kopię zapasową.

### Kopie zapasowe

```powershell
.\scripts\backup-db.ps1 -ComposeFile docker-compose.prod.yml
```

Skrypt zapisuje do `backups\` zrzuty `pg_dump -Fc` bazy aplikacji i bazy Keycloaka (katalog jest w `.gitignore`).
Na serwerze Linux to samo robi `scripts/backup-db.sh`, który można dodać do crona. Zrzut zawiera wszystkie dane,
także audit log, więc przechowuj go zaszyfrowany i poza serwerem.

Zrzut bazy nie obejmuje **klucza `AUDIT_HMAC_KEY`** ani **plików punktów kontrolnych**. Przechowuj je osobno
od zrzutu: kto ma zrzut, klucz i pliki naraz, może sfałszować dziennik razem z jego dowodami. Pliki punktów
skopiujesz z wolumenu tak:

```powershell
docker compose -f docker-compose.prod.yml cp audit_checkpoint:/var/lib/riskledger/checkpoints backups\checkpoints
```

Odtworzenie (zatrzymaj usługi, które zapisują do bazy):

```powershell
docker compose -f docker-compose.prod.yml stop backend osv_sync audit_checkpoint
```

```powershell
docker compose -f docker-compose.prod.yml cp backups\grc-20261130-020000.dump db:/tmp/restore.dump
```

```powershell
docker compose -f docker-compose.prod.yml exec db pg_restore -U grc -d grc --clean --if-exists --single-transaction /tmp/restore.dump
```

```powershell
docker compose -f docker-compose.prod.yml start backend osv_sync audit_checkpoint
```

Bazę Keycloaka odtwarza się tak samo (`-U keycloak -d keycloak`, przy zatrzymanym kontenerze `keycloak`). Po
odtworzeniu sprawdź spójność audit logu weryfikacją w panelu audytora. Punkty kontrolne utworzone **po** dacie
zrzutu pokażą się jako pliki, których nie ma w bazie – po odtworzeniu ze starszej kopii to oczekiwane; zapisz
w ustaleniach audytowych, z jakiej kopii odtworzono bazę.

### Sekrety i ich zmiana

- Sekrety są tylko w `.env` na serwerze (plik jest w `.gitignore`). Domyślne hasła z `docker-compose.yml` służą
  wyłącznie do developmentu; plik produkcyjny nie ma wartości domyślnych.
- **`JWT_SECRET`** podpisuje tokeny logowania lokalnego (`AUTH_MODE=local`). Aby go zmienić, wpisz nową wartość
  do `.env` i uruchom `docker compose -f docker-compose.prod.yml up -d backend`. Wszystkie wydane tokeny lokalne
  tracą ważność, więc użytkownicy logują się ponownie. Zmień go od razu, jeśli mógł wyciec. W trybie `oidc`
  tokeny podpisuje Keycloak, a klucze realmu zmienia się w Keycloaku (Realm settings → Keys).
- **`AUDIT_HMAC_KEY`** (klucz K łańcucha audit logu): **zmiana klucza nie jest obsługiwana.** Wpisy w wersji 2
  sprawdza się tym samym kluczem, którym je policzono, więc nowy klucz unieważniłby weryfikację całej
  dotychczasowej historii. Klucz ustaw raz, przed pierwszym uruchomieniem produkcji, i trzymaj kopię poza serwerem.
  Utrata klucza oznacza, że wpisów v2 nie da się już sprawdzić (zostają punkty kontrolne z tokenem TSA). Jeśli
  klucz mógł wyciec, zgłoś to jako incydent: napastnik z kluczem i dostępem do bazy może przeliczyć łańcuch, ale
  zmianę wpisów sprzed ostatniego punktu kontrolnego nadal wykryje weryfikacja.
- **`POSTGRES_PASSWORD`** i **`KEYCLOAK_DB_PASSWORD`** obowiązują tylko przy pierwszym starcie pustej bazy. Później
  zmień najpierw hasło w samej bazie, np.
  `docker compose -f docker-compose.prod.yml exec db psql -U grc -d grc -c "ALTER ROLE keycloak PASSWORD 'nowe'"`,
  potem w `.env`, a na koniec uruchom kontenery ponownie (`up -d`).
