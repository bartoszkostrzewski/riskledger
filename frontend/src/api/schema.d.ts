// Plik wygenerowany przez `npm run gen:api` z OpenAPI backendu – nie edytuj ręcznie.
// Po zmianie API uruchom generator ponownie; różnica w tym pliku pokazuje, co się zmieniło.

export interface paths {
    "/api/v1/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Login
         * @description Logowanie formularzem OAuth2: w polu `username` podaj e-mail.
         *
         *     Po serii nieudanych prób konto jest czasowo blokowane (ustawienia `login_*` w konfiguracji).
         *     Przy logowaniu przez Keycloak (AUTH_MODE=oidc) endpoint jest wyłączony (404).
         */
        post: operations["login_api_v1_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/config": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Auth Config
         * @description Sposób logowania dla frontendu (bez uwierzytelnienia): tryb i dane klienta OIDC. Nic poufnego.
         */
        get: operations["auth_config_api_v1_auth_config_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Me
         * @description Dostępne także przy wymuszonej zmianie hasła: frontend po polu `must_change_password` pokazuje formularz.
         */
        get: operations["me_api_v1_auth_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/change-password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Change Password
         * @description Zmiana własnego hasła. Po resecie przez administratora to jedyna operacja (poza /me), na którą API pozwala.
         */
        post: operations["change_password_api_v1_auth_change_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/me/responsibilities": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * My Responsibilities
         * @description Twoje odpowiedzialności: aktywa, których jesteś właścicielem, ryzyka i zadania (sekcja „Moje”).
         */
        get: operations["my_responsibilities_api_v1_auth_me_responsibilities_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/users": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Users */
        get: operations["list_users_api_v1_users_get"];
        put?: never;
        /** Create User */
        post: operations["create_user_api_v1_users_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/users/directory": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * User Directory
         * @description Imię, nazwisko i rola wszystkich kont – do wyboru właściciela aktywa, ryzyka lub wykonawcy zadania.
         *
         *     E-mail (unikalny klucz) dostaje tylko osoba, która wyznacza właścicieli; pozostali widzą null.
         */
        get: operations["user_directory_api_v1_users_directory_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/users/{user_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get User */
        get: operations["get_user_api_v1_users__user_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update User */
        patch: operations["update_user_api_v1_users__user_id__patch"];
        trace?: never;
    };
    "/api/v1/users/{user_id}/password-reset": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reset Keycloak Password
         * @description Hasło tymczasowe w Keycloaku (opcjonalnie też usunięcie TOTP); zmiana wymagana przy pierwszym logowaniu.
         *
         *     Hasło jest w odpowiedzi tylko raz i nigdzie nie jest zapisywane. Sesje osoby są kończone, zlecenie trafia do audit logu.
         */
        post: operations["reset_keycloak_password_api_v1_users__user_id__password_reset_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/role-requests": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Role Requests */
        get: operations["list_role_requests_api_v1_role_requests_get"];
        put?: never;
        /** Create Role Request */
        post: operations["create_role_request_api_v1_role_requests_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/role-requests/{request_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Approve Role Request
         * @description Zatwierdza wniosek i zmienia rolę w jednej transakcji. Rozpatruje członek zarządu inny niż osoba z wniosku.
         */
        post: operations["approve_role_request_api_v1_role_requests__request_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/role-requests/{request_id}/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reject Role Request */
        post: operations["reject_role_request_api_v1_role_requests__request_id__reject_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/delegations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Delegations
         * @description RM, zarząd i audytor widzą wszystkie zastępstwa; pozostali – te, w których są stroną.
         */
        get: operations["list_delegations_api_v1_delegations_get"];
        put?: never;
        /**
         * Create Delegation
         * @description Zastępstwo za siebie albo (Risk Manager) za inną osobę. Zastępca musi móc pełnić przejmowane odpowiedzialności.
         */
        post: operations["create_delegation_api_v1_delegations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/delegations/{delegation_id}/revoke": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Revoke Delegation
         * @description Odwołanie przed terminem: osoba zastępowana, autor zastępstwa albo Risk Manager.
         */
        post: operations["revoke_delegation_api_v1_delegations__delegation_id__revoke_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/assets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Assets
         * @description Domyślnie tylko aktywa w ewidencji; `include_archived=true` dołącza zarchiwizowane.
         *
         *     `sort` z `-` sortuje malejąco. Liczba wszystkich pasujących aktywów jest w nagłówku `X-Total-Count`.
         */
        get: operations["list_assets_api_v1_assets_get"];
        put?: never;
        /** Create Asset */
        post: operations["create_asset_api_v1_assets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/assets/{asset_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Asset */
        get: operations["get_asset_api_v1_assets__asset_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Asset */
        patch: operations["update_asset_api_v1_assets__asset_id__patch"];
        trace?: never;
    };
    "/api/v1/assets/{asset_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive Asset */
        post: operations["archive_asset_api_v1_assets__asset_id__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/assets/{asset_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Asset */
        post: operations["restore_asset_api_v1_assets__asset_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/assets/{asset_id}/dependencies": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Add Dependency
         * @description To aktywo (wspierające, np. serwer) wspiera aktywo podstawowe (np. bazę klientów).
         *
         *     Aktywo wspierające dziedziczy oceny CIA: efektywna ocena = max z własnej i ocen wspieranych aktywów,
         *     także pośrednio. Zależność tworząca cykl – 409. Zwraca aktywo wspierające z nowymi ocenami efektywnymi.
         */
        post: operations["add_dependency_api_v1_assets__asset_id__dependencies_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/assets/{asset_id}/dependencies/{primary_asset_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Remove Dependency
         * @description Usuwa zależność (wpis w audit logu zostaje). Zwraca aktywo wspierające z przeliczonymi ocenami.
         */
        delete: operations["remove_dependency_api_v1_assets__asset_id__dependencies__primary_asset_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/assets/{asset_id}/components": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Components
         * @description Pakiety aktywa z podatnościami wykrytymi przy ostatnim sprawdzeniu w OSV.dev (najpoważniejsze pierwsze).
         */
        get: operations["list_components_api_v1_assets__asset_id__components_get"];
        put?: never;
        /**
         * Add Component
         * @description Pakiet w aktywie typu oprogramowanie (Risk Manager albo właściciel aktywa). Sprawdzenie w OSV: zadanie w tle
         *     albo `POST …/components/scan`.
         */
        post: operations["add_component_api_v1_assets__asset_id__components_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/assets/{asset_id}/components/scan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Scan Components
         * @description „Sprawdź teraz”: pakiety aktywa w OSV.dev (Risk Manager). Błąd OSV zostaje w `scan_error` pakietów.
         */
        post: operations["scan_components_api_v1_assets__asset_id__components_scan_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/assets/{asset_id}/components/{component_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Remove Component
         * @description Usunięcie pakietu z opisu aktywa (np. po odinstalowaniu); zostaje wpis w audit logu.
         */
        delete: operations["remove_component_api_v1_assets__asset_id__components__component_id__delete"];
        options?: never;
        head?: never;
        /**
         * Update Component
         * @description Nowa wersja pakietu (np. po aktualizacji). Dotychczasowe podatności znikają do najbliższego sprawdzenia.
         */
        patch: operations["update_component_api_v1_assets__asset_id__components__component_id__patch"];
        trace?: never;
    };
    "/api/v1/threats": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Threats
         * @description Domyślnie po kodzie (zagrożenia bez kodu na końcu). Liczba wszystkich pasujących w `X-Total-Count`.
         */
        get: operations["list_threats_api_v1_threats_get"];
        put?: never;
        /** Create Threat */
        post: operations["create_threat_api_v1_threats_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/threats/{threat_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Threat */
        get: operations["get_threat_api_v1_threats__threat_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Threat */
        patch: operations["update_threat_api_v1_threats__threat_id__patch"];
        trace?: never;
    };
    "/api/v1/threats/{threat_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Archive Threat
         * @description Zarchiwizowane zagrożenie znika z katalogu, ale istniejące ryzyka nadal je wskazują.
         */
        post: operations["archive_threat_api_v1_threats__threat_id__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/threats/{threat_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Threat */
        post: operations["restore_threat_api_v1_threats__threat_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Risks
         * @description Ryzyka widoczne dla pytającego: pracownik dostaje tylko te, za które odpowiada (aktywo albo ryzyko).
         *
         *     Domyślnie `-score`: najpierw nieocenione, potem od najwyższego wyniku. Komórka macierzy
         *     (`likelihood` + `impact`) obejmuje, jak macierz, tylko otwarte ryzyka. Liczba wyników w `X-Total-Count`.
         */
        get: operations["list_risks_api_v1_risks_get"];
        put?: never;
        /**
         * Create Risk
         * @description Zgłoszenie (właściciel aktywa, bez oceny) albo rejestracja przez Risk Managera (opcjonalnie z oceną).
         *
         *     409, gdy para (aktywo, zagrożenie) jest już w rejestrze albo aktywo lub zagrożenie są zarchiwizowane.
         */
        post: operations["create_risk_api_v1_risks_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risks/matrix": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Risk Matrix
         * @description Macierz 5×5 otwartych ryzyk widocznych dla pytającego; poziomy i apetyt z obowiązującej wersji.
         */
        get: operations["risk_matrix_api_v1_risks_matrix_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risks/{risk_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Risk */
        get: operations["get_risk_api_v1_risks__risk_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Risk
         * @description Opis, podatność, proponowana strategia i właściciel ryzyka (Risk Manager).
         */
        patch: operations["update_risk_api_v1_risks__risk_id__patch"];
        trace?: never;
    };
    "/api/v1/risks/{risk_id}/fair": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Fair History
         * @description Analizy FAIR ryzyka, najnowsza pierwsza (obowiązuje najnowsza).
         */
        get: operations["fair_history_api_v1_risks__risk_id__fair_get"];
        put?: never;
        /**
         * Fair Run
         * @description Symulacja Monte Carlo (10 000 lat) dla szacunków częstości i straty w PLN (Risk Manager).
         *
         *     Wynik: średnia roczna strata (ALE), percentyle, szansa na stratę i krzywa przekroczenia strat. Ziarno
         *     losowania jest zapisywane, więc wynik da się odtworzyć. Każda analiza zostaje w historii i audit logu.
         */
        post: operations["fair_run_api_v1_risks__risk_id__fair_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risks/{risk_id}/assessments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Assessments
         * @description Historia ocen, najnowsza pierwsza.
         */
        get: operations["list_assessments_api_v1_risks__risk_id__assessments_get"];
        put?: never;
        /**
         * Assess Risk
         * @description Nowa ocena (Risk Manager): dopisuje wpis do historii i ustawia bieżącą ocenę ryzyka.
         */
        post: operations["assess_risk_api_v1_risks__risk_id__assessments_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risks/{risk_id}/treatment": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Choose Treatment
         * @description Wybór strategii przez właściciela ryzyka. Wymaga oceny; akceptacja czeka na osobną decyzję.
         */
        post: operations["choose_treatment_api_v1_risks__risk_id__treatment_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risks/{risk_id}/close": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Close Risk
         * @description Zamknięcie z powodem: „przestało istnieć” (Risk Manager) albo „zredukowane” (właściciel ryzyka;
         *     wszystkie zadania zweryfikowane, ryzyko szczątkowe w granicach apetytu). Zamknięte jest tylko do odczytu.
         */
        post: operations["close_risk_api_v1_risks__risk_id__close_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risks/{risk_id}/plans": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Create Plan
         * @description Nowe zadanie dla ryzyka (Risk Manager). Kontrola Annex A z listy `/api/v1/plans/annex-a-controls`.
         */
        post: operations["create_plan_api_v1_risks__risk_id__plans_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risks/{risk_id}/acceptances": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Risk Acceptances
         * @description Akceptacje ryzyka, najnowsze pierwsze.
         */
        get: operations["risk_acceptances_api_v1_risks__risk_id__acceptances_get"];
        put?: never;
        /**
         * Request Acceptance
         * @description Właściciel ryzyka akceptuje ryzyko: w granicach apetytu decyzja od razu, ponad apetytem wniosek do zarządu.
         */
        post: operations["request_acceptance_api_v1_risks__risk_id__acceptances_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/plans/annex-a-controls": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Annex A Controls
         * @description Kontrole ISO/IEC 27001:2022 Annex A (93) – dane referencyjne do wyboru w planie.
         */
        get: operations["annex_a_controls_api_v1_plans_annex_a_controls_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/plans": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Plans
         * @description Plany widoczne dla pytającego: pracownik dostaje swoje zadania i plany swoich ryzyk lub aktywów.
         *
         *     Domyślnie według terminu (bez terminu na końcu). Liczba wyników w `X-Total-Count`.
         */
        get: operations["list_plans_api_v1_plans_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/plans/{plan_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Plan */
        get: operations["get_plan_api_v1_plans__plan_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Plan
         * @description Tytuł, opis, kontrola Annex A, wykonawca i termin (Risk Manager).
         */
        patch: operations["update_plan_api_v1_plans__plan_id__patch"];
        trace?: never;
    };
    "/api/v1/plans/{plan_id}/start": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Start Plan
         * @description Wykonawca rozpoczyna zadanie (także po odrzuceniu zgłoszenia).
         */
        post: operations["start_plan_api_v1_plans__plan_id__start_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/plans/{plan_id}/submissions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Submissions
         * @description Zgłoszenia wykonania z decyzjami, najnowsze pierwsze.
         */
        get: operations["list_submissions_api_v1_plans__plan_id__submissions_get"];
        put?: never;
        /**
         * Submit Plan
         * @description Wykonawca zgłasza wykonanie z dowodem. Każde zgłoszenie to nowy wpis; poprzednie zostają.
         */
        post: operations["submit_plan_api_v1_plans__plan_id__submissions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/plans/{plan_id}/verify": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Verify Plan
         * @description Risk Manager inny niż wykonawca potwierdza wykonanie (jedyny RM – jako wyjątek no_independent_review).
         */
        post: operations["verify_plan_api_v1_plans__plan_id__verify_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/plans/{plan_id}/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reject Plan
         * @description Odrzucenie zgłoszenia z uzasadnieniem; zadanie wraca do wykonawcy.
         */
        post: operations["reject_plan_api_v1_plans__plan_id__reject_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/plans/{plan_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Cancel Plan
         * @description Risk Manager anuluje niezakończone zadanie z uzasadnieniem; zadanie zostaje w historii.
         */
        post: operations["cancel_plan_api_v1_plans__plan_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risk-settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Current Settings
         * @description Obowiązujący apetyt na ryzyko i progi poziomów.
         */
        get: operations["current_settings_api_v1_risk_settings_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risk-settings/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Settings Versions
         * @description Wszystkie wersje i wnioski (oczekujące, zatwierdzone, odrzucone), najnowsze pierwsze.
         */
        get: operations["settings_versions_api_v1_risk_settings_versions_get"];
        put?: never;
        /**
         * Propose Settings
         * @description Wniosek Risk Managera o nowy apetyt lub progi. Naraz czeka najwyżej jeden wniosek (409).
         */
        post: operations["propose_settings_api_v1_risk_settings_versions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risk-settings/versions/{settings_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Approve Settings
         * @description Członek zarządu zatwierdza wniosek: powstaje nowa obowiązująca wersja.
         */
        post: operations["approve_settings_api_v1_risk_settings_versions__settings_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/risk-settings/versions/{settings_id}/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reject Settings
         * @description Odrzucenie wniosku z uzasadnieniem; obowiązująca wersja się nie zmienia.
         */
        post: operations["reject_settings_api_v1_risk_settings_versions__settings_id__reject_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/acceptances": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Acceptances
         * @description Kolejki: `status=pending` (zarząd), `review_required` / `expired` (przegląd), `exception_only` (audytor).
         */
        get: operations["list_acceptances_api_v1_acceptances_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/acceptances/{acceptance_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Approve Acceptance
         * @description Członek zarządu inny niż właściciel ryzyka akceptuje ryzyko ponad apetytem.
         */
        post: operations["approve_acceptance_api_v1_acceptances__acceptance_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/acceptances/{acceptance_id}/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reject Acceptance
         * @description Odrzucenie wniosku z uzasadnieniem.
         */
        post: operations["reject_acceptance_api_v1_acceptances__acceptance_id__reject_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/acceptances/{acceptance_id}/revoke": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Revoke Acceptance
         * @description Cofnięcie przez akceptującego albo zarząd (oczekujący wniosek wycofuje jego autor); ryzyko wraca do decyzji.
         */
        post: operations["revoke_acceptance_api_v1_acceptances__acceptance_id__revoke_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/dashboard/fair": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Dashboard Fair
         * @description Łączna ekspozycja w PLN (suma ALE otwartych ryzyk z analizą FAIR) i 5 największych ryzyk.
         */
        get: operations["dashboard_fair_api_v1_dashboard_fair_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/dashboard/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Dashboard Summary
         * @description Liczniki dla paneli (ryzyka, apetyt, zadania, akceptacje) z danych widocznych dla pytającego.
         */
        get: operations["dashboard_summary_api_v1_dashboard_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/audit-log": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Audit Log
         * @description Najnowsze wpisy jako pierwsze. Filtry łączą się warunkiem AND.
         *
         *     Pełny dziennik widzi audytor; pracownik dostaje wyłącznie wpisy o własnych działaniach.
         */
        get: operations["list_audit_log_api_v1_audit_log_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/audit-log/verify": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Verify Audit Log
         * @description Przelicza łańcuch hashy od pierwszego wpisu (tylko audytor).
         *
         *     Podaj zapisany wcześniej checkpoint (`checkpoint_entry_id` + `checkpoint_hash`), żeby wykryć także
         *     usunięcie ostatnich wpisów albo przepisanie łańcucha od nowa. Każda weryfikacja zostaje w dzienniku
         *     jako `integrity_verified` (dowód regularnego przeglądu).
         */
        get: operations["verify_audit_log_api_v1_audit_log_verify_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/audit-log/checkpoints": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Checkpoints
         * @description Zapisane punkty kontrolne łańcucha (najnowsze pierwsze), ze statusem znacznika czasu TSA. Tylko audytor.
         */
        get: operations["list_checkpoints_api_v1_audit_log_checkpoints_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/audit-log/checkpoints/{checkpoint_id}/{kind}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Download Checkpoint
         * @description Treść punktu (.json) albo odpowiedź TSA (.tsr) do niezależnej weryfikacji, np.
         *     `openssl ts -verify -data checkpoint.json -in checkpoint.tsr -CAfile tsa-ca.pem`.
         */
        get: operations["download_checkpoint_api_v1_audit_log_checkpoints__checkpoint_id___kind__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Findings
         * @description Audytor, RM i zarząd widzą wszystkie ustalenia; pracownik – te, za których działania odpowiada.
         */
        get: operations["list_findings_api_v1_findings_get"];
        put?: never;
        /**
         * Create Finding
         * @description Nowe ustalenie (audytor), opcjonalnie powiązane z aktywem, ryzykiem i kontrolą Annex A.
         */
        post: operations["create_finding_api_v1_findings_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Finding */
        get: operations["get_finding_api_v1_findings__finding_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/action": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Plan Finding
         * @description Działanie korygujące, odpowiedzialny i termin (Risk Manager); można je zmienić przed wykonaniem.
         */
        post: operations["plan_finding_api_v1_findings__finding_id__action_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/done": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Report Finding
         * @description Zgłoszenie wykonania działania przez odpowiedzialnego (albo jego zastępcę) lub Risk Managera.
         */
        post: operations["report_finding_api_v1_findings__finding_id__done_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/close": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Close Finding
         * @description Zamknięcie przez audytora innego niż zgłaszający – bez wyjątku.
         */
        post: operations["close_finding_api_v1_findings__finding_id__close_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/findings/{finding_id}/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reject Finding
         * @description Odrzucenie wykonania z uzasadnieniem (audytor inny niż zgłaszający); działanie wraca do odpowiedzialnego.
         */
        post: operations["reject_finding_api_v1_findings__finding_id__reject_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reports/risk-register.pdf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Risk Register
         * @description Rejestr ryzyk: podsumowanie, macierze 5×5, ryzyka ponad apetytem, rejestr i plany.
         *
         *     Zawiera to, co pytający widzi w aplikacji. Raport audytora ma też punkt kontrolny audit logu.
         *     Każde wygenerowanie zostaje w dzienniku jako `report_generated` z hashem SHA-256 pliku
         *     (ten sam hash jest w nagłówku `X-Content-SHA256`).
         */
        get: operations["risk_register_api_v1_reports_risk_register_pdf_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reports/risk-register.csv": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Risk Register Csv
         * @description Rejestr ryzyk w CSV (jeden wiersz na ryzyko) do dalszej analizy w arkuszu. Te same dane i ten sam
         *     wpis w audit logu (z hashem pliku) co raport PDF. Wartości mogące być formułą arkusza są zneutralizowane.
         */
        get: operations["risk_register_csv_api_v1_reports_risk_register_csv_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reports/asset-register.pdf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Asset Register
         * @description Rejestr aktywów: aktywa w ewidencji z ocenami CIA (własnymi i efektywnymi), krytycznością,
         *     zależnościami i liczbą otwartych ryzyk. Generowanie zostaje w audit logu z hashem pliku.
         */
        get: operations["asset_register_api_v1_reports_asset_register_pdf_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reports/asset-register.csv": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Asset Register Csv
         * @description Rejestr aktywów w CSV (jeden wiersz na aktywo), z tym samym wpisem w audit logu co PDF.
         */
        get: operations["asset_register_csv_api_v1_reports_asset_register_csv_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reports/soa.pdf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Soa
         * @description Deklaracja stosowania: 93 kontrole Annex A, uzasadnienia, stan wdrożenia i powiązane ryzyka.
         *
         *     Wersja niezatwierdzona jest oznaczona jako projekt. Generowanie zostaje w audit logu z hashem pliku.
         */
        get: operations["soa_api_v1_reports_soa_pdf_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/soa/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Versions
         * @description Wersje deklaracji stosowania, najnowsze pierwsze; `current` = obowiązująca (ostatnia zatwierdzona).
         */
        get: operations["list_versions_api_v1_soa_versions_get"];
        put?: never;
        /**
         * Create Draft
         * @description Nowa wersja robocza (Risk Manager): kopia ostatniej wersji albo 93 kontrole Annex A przy pierwszej.
         *
         *     409, gdy jest już wersja robocza albo wniosek czekający na decyzję.
         */
        post: operations["create_draft_api_v1_soa_versions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/soa/versions/{version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Version
         * @description Wersja z 93 pozycjami i ryzykami, których plany wskazują daną kontrolę (stan bieżący).
         */
        get: operations["get_version_api_v1_soa_versions__version_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/soa/versions/{version_id}/entries/{control_code}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Entry
         * @description Zmiana pozycji w wersji roboczej (np. `A.8.13`). Wyłączenie kontroli zeruje stan wdrożenia.
         */
        patch: operations["update_entry_api_v1_soa_versions__version_id__entries__control_code__patch"];
        trace?: never;
    };
    "/api/v1/soa/versions/{version_id}/submit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Submit
         * @description Wysłanie do zatwierdzenia. 409 z listą `incomplete`, gdy pozycjom brakuje uzasadnienia lub stanu wdrożenia.
         */
        post: operations["submit_api_v1_soa_versions__version_id__submit_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/soa/versions/{version_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Approve
         * @description Zatwierdzenie przez członka zarządu (innego niż autor wersji). Wersja dostaje numer i zaczyna obowiązywać.
         */
        post: operations["approve_api_v1_soa_versions__version_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/soa/versions/{version_id}/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reject
         * @description Odrzucenie z uzasadnieniem. Risk Manager zakłada nową wersję roboczą – kopię odrzuconej.
         */
        post: operations["reject_api_v1_soa_versions__version_id__reject_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Health
         * @description Healthcheck – sprawdza też połączenie z PostgreSQL.
         */
        get: operations["health_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AcceptanceApprove */
        AcceptanceApprove: {
            /** Note */
            note?: string | null;
            /**
             * Governance Exception
             * @description Jedyny członek zarządu decyduje o akceptacji własnego ryzyka (oznaczony wyjątek)
             * @default false
             */
            governance_exception: boolean;
        };
        /** AcceptanceRead */
        AcceptanceRead: {
            /** Id */
            id: number;
            /** Risk Id */
            risk_id: number;
            /** Asset Name */
            asset_name: string;
            /** Threat Name */
            threat_name: string;
            /** @description Status z uwzględnieniem terminu ważności (expired liczone z daty) */
            status: components["schemas"]["AcceptanceStatus"];
            /** Accepted Score */
            accepted_score: number;
            /**
             * Appetite
             * @description Apetyt w chwili wniosku
             */
            appetite: number;
            /** Settings Version */
            settings_version: number | null;
            /** Within Appetite */
            within_appetite: boolean;
            /** Justification */
            justification: string;
            /** Controls */
            controls: string | null;
            /**
             * Valid Until
             * Format: date
             */
            valid_until: string;
            /** Requested By Name */
            requested_by_name: string;
            /**
             * Requested At
             * Format: date-time
             */
            requested_at: string;
            /** Decided By Name */
            decided_by_name: string | null;
            /** Decided At */
            decided_at: string | null;
            /** Decision Note */
            decision_note: string | null;
            /**
             * Exception
             * @description governance – jedyny członek zarządu zdecydował o własnym ryzyku
             */
            exception: string | null;
            /**
             * On Behalf Of Name
             * @description Wniosek / decyzja zastępcy – w czyim imieniu
             */
            on_behalf_of_name?: string | null;
            /** Review Reason */
            review_reason: string | null;
            /** Revoked By Name */
            revoked_by_name: string | null;
            /** Revoked At */
            revoked_at: string | null;
            /** Revoke Reason */
            revoke_reason: string | null;
            /**
             * Can
             * @description Wskazówka dla UI (approve, reject, revoke; approve_governance – tylko z wyjątkiem governance)
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /** AcceptanceReject */
        AcceptanceReject: {
            /**
             * Note
             * @description Uzasadnienie odrzucenia (wymagane)
             */
            note: string;
            /**
             * Governance Exception
             * @default false
             */
            governance_exception: boolean;
        };
        /**
         * AcceptanceRequest
         * @description Akceptacja właściciela ryzyka. W granicach apetytu obowiązuje od razu, ponad apetytem trafia do zarządu.
         */
        AcceptanceRequest: {
            /** Justification */
            justification: string;
            /**
             * Controls
             * @description Istniejące zabezpieczenia, które ograniczają ryzyko
             */
            controls?: string | null;
            /**
             * Valid Until
             * Format: date
             * @description Termin ważności akceptacji (po nim ryzyko wraca do decyzji)
             */
            valid_until: string;
        };
        /** AcceptanceRevoke */
        AcceptanceRevoke: {
            /** Reason */
            reason: string;
        };
        /**
         * AcceptanceStatus
         * @description Akceptacja ryzyka. Aktywne (blokują kolejną): PENDING i VALID.
         * @enum {string}
         */
        AcceptanceStatus: "pending" | "rejected" | "valid" | "review_required" | "expired" | "revoked" | "superseded";
        /** AnnexAControlRead */
        AnnexAControlRead: {
            /** Code */
            code: string;
            /** Title */
            title: string;
            /** Theme */
            theme: string;
        };
        /**
         * AssessmentCreate
         * @description Ocena Risk Managera. Wartości szczątkowe podaje się parą albo wcale.
         */
        AssessmentCreate: {
            /**
             * Likelihood
             * @description Skala 1–5
             */
            likelihood: number;
            /**
             * Impact
             * @description Skala 1–5
             */
            impact: number;
            /** Residual Likelihood */
            residual_likelihood?: number | null;
            /** Residual Impact */
            residual_impact?: number | null;
            /** Rationale */
            rationale?: string | null;
            /**
             * Next Review On
             * @description Termin następnego przeglądu. Domyślnie według poziomu ryzyka (szczątkowego, jeśli podano): krytyczne – 3 miesiące, wysokie – 6, średnie i niskie – 12
             */
            next_review_on?: string | null;
        };
        /** AssessmentRead */
        AssessmentRead: {
            /** Id */
            id: number;
            /** Likelihood */
            likelihood: number;
            /** Impact */
            impact: number;
            /** Score */
            score: number;
            /**
             * Level
             * @enum {string}
             */
            level: "low" | "medium" | "high" | "critical";
            /** Residual Likelihood */
            residual_likelihood: number | null;
            /** Residual Impact */
            residual_impact: number | null;
            /** Residual Score */
            residual_score: number | null;
            /** Residual Level */
            residual_level: ("low" | "medium" | "high" | "critical") | null;
            /** Rationale */
            rationale: string | null;
            /** Next Review On */
            next_review_on: string | null;
            /** Assessed By Id */
            assessed_by_id: number;
            /** Assessed By Name */
            assessed_by_name: string;
            /**
             * Assessed At
             * Format: date-time
             */
            assessed_at: string;
        };
        /** AssetCreate */
        AssetCreate: {
            /** Name */
            name: string;
            /** Description */
            description?: string | null;
            asset_type: components["schemas"]["AssetType"];
            /** @default internal */
            classification: components["schemas"]["Classification"];
            /** Location */
            location?: string | null;
            /**
             * Confidentiality
             * @description Skala 1–3
             */
            confidentiality: number;
            /**
             * Integrity
             * @description Skala 1–3
             */
            integrity: number;
            /**
             * Availability
             * @description Skala 1–3
             */
            availability: number;
            /** Owner Id */
            owner_id?: number | null;
        };
        /** AssetRead */
        AssetRead: {
            /** Name */
            name: string;
            /** Description */
            description?: string | null;
            asset_type: components["schemas"]["AssetType"];
            /** @default internal */
            classification: components["schemas"]["Classification"];
            /** Location */
            location?: string | null;
            /**
             * Confidentiality
             * @description Skala 1–3
             */
            confidentiality: number;
            /**
             * Integrity
             * @description Skala 1–3
             */
            integrity: number;
            /**
             * Availability
             * @description Skala 1–3
             */
            availability: number;
            /** Owner Id */
            owner_id?: number | null;
            /** Id */
            id: number;
            /**
             * Effective Confidentiality
             * @description Max z własnej oceny i ocen wspieranych aktywów (1–3)
             */
            effective_confidentiality: number;
            /** Effective Integrity */
            effective_integrity: number;
            /** Effective Availability */
            effective_availability: number;
            /**
             * Criticality
             * @description max(C, I, A) z ocen efektywnych – z dziedziczeniem od wspieranych aktywów
             */
            criticality: number;
            /**
             * Criticality Inherited
             * @description Krytyczność wyższa od wynikającej z własnych ocen
             */
            criticality_inherited: boolean;
            /**
             * Supports
             * @description Aktywa podstawowe, które to aktywo wspiera
             */
            supports?: components["schemas"]["AssetRef"][];
            /**
             * Supported By
             * @description Aktywa wspierające to aktywo
             */
            supported_by?: components["schemas"]["AssetRef"][];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Archived At */
            archived_at: string | null;
            /**
             * My Relation
             * @description Twoja relacja z obiektem, np. asset_owner
             */
            my_relation?: string[];
            /**
             * Can
             * @description Wskazówka dla UI (edit, change_owner, archive, restore, report_risk, manage_components, scan_vulnerabilities, manage_dependencies). Zapis i tak autoryzuje się ponownie
             */
            can?: {
                [key: string]: boolean;
            };
            /**
             * Suggested Impact
             * @description Podpowiedź skutku (1–5) z krytyczności: 1→1, 2→3, 3→5. Risk Manager może ją zmienić
             */
            readonly suggested_impact: number;
        };
        /** AssetRef */
        AssetRef: {
            /** Id */
            id: number;
            /** Name */
            name: string;
        };
        /**
         * AssetType
         * @enum {string}
         */
        AssetType: "information" | "software" | "hardware" | "service" | "people" | "facility";
        /**
         * AssetUpdate
         * @description Częściowa aktualizacja: wysyłasz tylko pola do zmiany. null czyści pole opcjonalne.
         */
        AssetUpdate: {
            /** Name */
            name?: string | null;
            /** Description */
            description?: string | null;
            asset_type?: components["schemas"]["AssetType"] | null;
            classification?: components["schemas"]["Classification"] | null;
            /** Location */
            location?: string | null;
            /** Confidentiality */
            confidentiality?: number | null;
            /** Integrity */
            integrity?: number | null;
            /** Availability */
            availability?: number | null;
            /** Owner Id */
            owner_id?: number | null;
        };
        /**
         * AuditAction
         * @enum {string}
         */
        AuditAction: "create" | "update" | "archive" | "restore" | "delete" | "approve" | "reject" | "login" | "login_failed" | "account_locked" | "integrity_verified" | "report_generated" | "audit_checkpoint_created";
        /** AuditLogRead */
        AuditLogRead: {
            /** Id */
            id: number;
            /**
             * Occurred At
             * Format: date-time
             */
            occurred_at: string;
            /** Actor Id */
            actor_id: number | null;
            /** Actor Email */
            actor_email: string;
            action: components["schemas"]["AuditAction"];
            /** Entity Type */
            entity_type: string;
            /** Entity Id */
            entity_id: number;
            /** Changes */
            changes: {
                [key: string]: components["schemas"]["FieldChange"];
            };
            /** Prev Hash */
            prev_hash: string;
            /** Hash */
            hash: string;
            /** Hash Version */
            hash_version: number;
        };
        /**
         * AuditVerifyRead
         * @description Wynik przeliczenia łańcucha hashy od pierwszego wpisu i sprawdzenia punktów kontrolnych.
         */
        AuditVerifyRead: {
            /**
             * Valid
             * @description Łańcuch spójny i wszystkie punkty kontrolne zgodne
             */
            valid: boolean;
            /** Chain Valid */
            chain_valid: boolean;
            /** Checkpoints Valid */
            checkpoints_valid: boolean;
            /**
             * First Problem
             * @description Pierwszy niezgodny element (łańcuch albo punkt)
             */
            first_problem?: string | null;
            /** Checkpoints */
            checkpoints?: components["schemas"]["CheckpointCheckRead"][];
            /**
             * Last Hash Version
             * @description Wersja algorytmu ostatniego wpisu
             */
            last_hash_version?: number | null;
            /** Entries Checked */
            entries_checked: number;
            /** Last Entry Id */
            last_entry_id: number | null;
            /**
             * Chain Hash
             * @description Hash ostatniego poprawnego wpisu – zapisz go jako checkpoint poza systemem
             */
            chain_hash: string;
            /** First Broken Id */
            first_broken_id?: number | null;
            /** Reason */
            reason?: string | null;
            /**
             * Checkpoint Matches
             * @description None, gdy nie podano checkpointu
             */
            checkpoint_matches?: boolean | null;
            /** Algorithm */
            algorithm: string;
            /** Hash Version */
            hash_version: number;
            /**
             * Verified At
             * Format: date-time
             */
            verified_at: string;
        };
        /**
         * AuthConfig
         * @description Jak logować się do aplikacji: hasłem w aplikacji (local) albo przez Keycloak (oidc, Authorization Code + PKCE).
         */
        AuthConfig: {
            /**
             * Mode
             * @enum {string}
             */
            mode: "local" | "oidc";
            /**
             * Issuer
             * @description Adres realmu Keycloaka (OIDC authority)
             */
            issuer?: string | null;
            /**
             * Client Id
             * @description Publiczny klient frontendu
             */
            client_id?: string | null;
        };
        /** Body_login_api_v1_auth_login_post */
        Body_login_api_v1_auth_login_post: {
            /** Grant Type */
            grant_type?: string | null;
            /** Username */
            username: string;
            /**
             * Password
             * Format: password
             */
            password: string;
            /**
             * Scope
             * @default
             */
            scope: string;
            /** Client Id */
            client_id?: string | null;
            /**
             * Client Secret
             * Format: password
             */
            client_secret?: string | null;
        };
        /**
         * CheckpointCheckRead
         * @description Wynik sprawdzenia punktu kontrolnego z bazy albo z pliku poza bazą.
         */
        CheckpointCheckRead: {
            /**
             * Source
             * @enum {string}
             */
            source: "database" | "file";
            /** Id */
            id: number | null;
            /** Created At */
            created_at: string | null;
            /** Last Entry Id */
            last_entry_id: number | null;
            /** Chain Hash */
            chain_hash: string;
            /**
             * Status
             * @enum {string}
             */
            status: "timestamped" | "tsa_failed";
            /** Gen Time */
            gen_time: string | null;
            /** Tsa Name */
            tsa_name: string | null;
            /**
             * Chain Matches
             * @description Wpis z punktu istnieje i ma ten sam hash co w chwili punktu
             */
            chain_matches: boolean;
            /**
             * Token Valid
             * @description Token TSA potwierdza punkt; null: brak tokenu albo nie sprawdzono
             */
            token_valid: boolean | null;
            /**
             * Logged
             * @description W dzienniku jest wpis o utworzeniu punktu (null dla punktu z pliku)
             */
            logged: boolean | null;
            /**
             * File Present
             * @description Plik punktu leży w katalogu poza bazą; null: katalogu brak
             */
            file_present: boolean | null;
            /**
             * Problem
             * @description Wykryte naruszenie; null – punkt zgodny
             */
            problem: string | null;
            /** Note */
            note?: string | null;
            /** Ok */
            ok: boolean;
        };
        /**
         * CheckpointRead
         * @description Zapisany punkt kontrolny (tylko audytor).
         */
        CheckpointRead: {
            /** Id */
            id: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Last Entry Id */
            last_entry_id: number | null;
            /** Chain Hash */
            chain_hash: string;
            /** Entries */
            entries: number;
            /** Hash Version */
            hash_version: number;
            /**
             * Status
             * @enum {string}
             */
            status: "timestamped" | "tsa_failed";
            /** Gen Time */
            gen_time: string | null;
            /** Tsa Name */
            tsa_name: string | null;
            /** Tsa Url */
            tsa_url: string;
            /** Error */
            error: string | null;
            /**
             * Can
             * @description download_statement, download_token
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /**
         * Classification
         * @enum {string}
         */
        Classification: "public" | "internal" | "confidential" | "secret";
        /**
         * CloseReason
         * @description Powód zamknięcia ryzyka; wymagania sprawdza risks/workflow.py.
         * @enum {string}
         */
        CloseReason: "no_longer_exists" | "reduced" | "accepted";
        /** ComponentCreate */
        ComponentCreate: {
            /**
             * Ecosystem
             * @description Ekosystem pakietu jak w OSV.dev, np. PyPI, npm, Maven
             * @enum {string}
             */
            ecosystem: "PyPI" | "npm" | "Maven" | "Go" | "NuGet" | "crates.io" | "RubyGems" | "Packagist" | "Pub" | "Hex" | "Debian" | "Alpine" | "Ubuntu";
            /** Name */
            name: string;
            /**
             * Version
             * @description Dokładna wersja, np. 4.2.1
             */
            version: string;
        };
        /** ComponentRead */
        ComponentRead: {
            /** Id */
            id: number;
            /** Asset Id */
            asset_id: number;
            /** Ecosystem */
            ecosystem: string;
            /** Name */
            name: string;
            /** Version */
            version: string;
            /** Last Scanned At */
            last_scanned_at: string | null;
            /** Scan Error */
            scan_error: string | null;
            /** Vulnerabilities */
            vulnerabilities: components["schemas"]["VulnerabilityRead"][];
            /**
             * Can
             * @description Wskazówka dla UI (edit, remove)
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /** ComponentUpdate */
        ComponentUpdate: {
            /** Version */
            version: string;
        };
        /**
         * DashboardSummary
         * @description Liczniki dla paneli – liczone z ryzyk, zadań i akceptacji, które pytający może zobaczyć.
         */
        DashboardSummary: {
            /** Appetite */
            appetite: number;
            /** Settings Version */
            settings_version: number | null;
            /** Risks Open */
            risks_open: number;
            /** Risks Unassessed */
            risks_unassessed: number;
            /** Risks High Or Critical */
            risks_high_or_critical: number;
            /** Risks Above Appetite */
            risks_above_appetite: number;
            /** Risks Above Appetite Without Treatment */
            risks_above_appetite_without_treatment: number;
            /** Risks Without Owner */
            risks_without_owner: number;
            /** Risks Accepted */
            risks_accepted: number;
            /**
             * Risks Review Due
             * @description Otwarte ryzyka z terminem przeglądu dziś lub wcześniej
             */
            risks_review_due: number;
            /**
             * Plans Total
             * @description Zadania bez anulowanych
             */
            plans_total: number;
            /** Plans Verified */
            plans_verified: number;
            /** Plans Submitted */
            plans_submitted: number;
            /** Plans Overdue */
            plans_overdue: number;
            /**
             * Plans Progress
             * @description Procent zweryfikowanych zadań (0–100)
             */
            plans_progress: number;
            /** Acceptances Pending */
            acceptances_pending: number;
            /**
             * Acceptances To Review
             * @description Do przeglądu albo wygasłe
             */
            acceptances_to_review: number;
        };
        /**
         * DelegationCreate
         * @description Zastępstwo na czas nieobecności. Bez delegator_id – za siebie; za inną osobę ustawia je Risk Manager.
         */
        DelegationCreate: {
            /**
             * Delegator Id
             * @description Osoba zastępowana (domyślnie Ty)
             */
            delegator_id?: number | null;
            /** Delegate Id */
            delegate_id: number;
            /**
             * Covers Assets
             * @description Odpowiedzialność właściciela aktywa
             * @default false
             */
            covers_assets: boolean;
            /**
             * Covers Risks
             * @description Odpowiedzialność właściciela ryzyka
             * @default false
             */
            covers_risks: boolean;
            /**
             * Covers Tasks
             * @description Zadania (wykonawca planu mitygacji)
             * @default false
             */
            covers_tasks: boolean;
            /**
             * Starts On
             * Format: date
             */
            starts_on: string;
            /**
             * Ends On
             * Format: date
             */
            ends_on: string;
            /** Reason */
            reason: string;
        };
        /** DelegationRead */
        DelegationRead: {
            /** Id */
            id: number;
            /** Delegator Id */
            delegator_id: number;
            /** Delegator Name */
            delegator_name: string;
            /** Delegate Id */
            delegate_id: number;
            /** Delegate Name */
            delegate_name: string;
            /** Covers Assets */
            covers_assets: boolean;
            /** Covers Risks */
            covers_risks: boolean;
            /** Covers Tasks */
            covers_tasks: boolean;
            /**
             * Starts On
             * Format: date
             */
            starts_on: string;
            /**
             * Ends On
             * Format: date
             */
            ends_on: string;
            /** Reason */
            reason: string;
            /**
             * Status
             * @description Liczone z dat i odwołania
             * @enum {string}
             */
            status: "planned" | "active" | "expired" | "revoked";
            /** Created By Name */
            created_by_name: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Revoked By Name */
            revoked_by_name: string | null;
            /** Revoked At */
            revoked_at: string | null;
            /**
             * My Relation
             * @description delegator (zastępowany) albo delegate (zastępca)
             */
            my_relation?: string[];
            /**
             * Can
             * @description Wskazówka dla UI (revoke)
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /** DependencyCreate */
        DependencyCreate: {
            /**
             * Primary Asset Id
             * @description Aktywo podstawowe (np. informacja, proces), które to aktywo wspiera
             */
            primary_asset_id: number;
        };
        /** EntryRead */
        EntryRead: {
            /** Control Code */
            control_code: string;
            /** Title */
            title: string;
            /** Theme */
            theme: string;
            /** Applicable */
            applicable: boolean;
            implementation: components["schemas"]["Implementation"] | null;
            /** Justification */
            justification: string | null;
            /**
             * Complete
             * @description Ma uzasadnienie i (jeśli ma zastosowanie) stan wdrożenia
             */
            complete: boolean;
            /** Linked Risks */
            linked_risks?: components["schemas"]["LinkedRisk"][];
        };
        /**
         * EntryUpdate
         * @description Zmiana pozycji w wersji roboczej; pola pominięte zostają bez zmian.
         */
        EntryUpdate: {
            /** Applicable */
            applicable?: boolean | null;
            /** @description Stan wdrożenia (tylko dla kontroli mających zastosowanie) */
            implementation?: components["schemas"]["Implementation"] | null;
            /**
             * Justification
             * @description Uzasadnienie włączenia albo wyłączenia kontroli
             */
            justification?: string | null;
        };
        /**
         * FairCreate
         * @description Szacunki trzypunktowe (minimum / najbardziej prawdopodobna / maksimum) dla częstości i straty.
         */
        FairCreate: {
            /**
             * Frequency Min
             * @description Zdarzenia straty na rok
             */
            frequency_min: number;
            /**
             * Frequency Most Likely
             * @description Zdarzenia straty na rok
             */
            frequency_most_likely: number;
            /**
             * Frequency Max
             * @description Zdarzenia straty na rok
             */
            frequency_max: number;
            /**
             * Loss Min
             * @description Strata z jednego zdarzenia w PLN
             */
            loss_min: number;
            /**
             * Loss Most Likely
             * @description Strata z jednego zdarzenia w PLN
             */
            loss_most_likely: number;
            /**
             * Loss Max
             * @description Strata z jednego zdarzenia w PLN
             */
            loss_max: number;
            /**
             * Rationale
             * @description Skąd szacunki: dane o incydentach, raporty branżowe, opinia ekspercka
             */
            rationale: string;
        };
        /** FairRead */
        FairRead: {
            /** Id */
            id: number;
            /** Risk Id */
            risk_id: number;
            /** Frequency Min */
            frequency_min: number;
            /** Frequency Most Likely */
            frequency_most_likely: number;
            /** Frequency Max */
            frequency_max: number;
            /** Loss Min */
            loss_min: number;
            /** Loss Most Likely */
            loss_most_likely: number;
            /** Loss Max */
            loss_max: number;
            /** Rationale */
            rationale: string;
            /** Iterations */
            iterations: number;
            /**
             * Seed
             * @description Ziarno losowania – ten sam wynik da się odtworzyć
             */
            seed: number;
            /**
             * Ale
             * @description Średnia roczna strata (PLN)
             */
            ale: number;
            /** P10 */
            p10: number;
            /**
             * P50
             * @description Mediana rocznej straty (PLN)
             */
            p50: number;
            /** P90 */
            p90: number;
            /** P95 */
            p95: number;
            /**
             * Probability Of Loss
             * @description Odsetek lat z jakąkolwiek stratą
             */
            probability_of_loss: number;
            /**
             * Lec
             * @description Krzywa przekroczenia strat (LEC)
             */
            lec: components["schemas"]["LecPoint"][];
            /** Created By Name */
            created_by_name: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /** FairRiskItem */
        FairRiskItem: {
            /** Risk Id */
            risk_id: number;
            /** Asset Name */
            asset_name: string;
            /** Threat Name */
            threat_name: string;
            /** Ale */
            ale: number;
            /** P90 */
            p90: number;
            /**
             * Assessed At
             * Format: date-time
             */
            assessed_at: string;
        };
        /** FairSummary */
        FairSummary: {
            /**
             * Total Ale
             * @description Suma średnich rocznych strat otwartych ryzyk z analizą FAIR (PLN)
             */
            total_ale: number;
            /** Risks With Fair */
            risks_with_fair: number;
            /** Open Risks */
            open_risks: number;
            /**
             * Top
             * @description Największe ryzyka według ALE
             */
            top: components["schemas"]["FairRiskItem"][];
        };
        /** FieldChange */
        FieldChange: {
            /** Old */
            old?: unknown;
            /** New */
            new?: unknown;
        };
        /**
         * FindingClassification
         * @enum {string}
         */
        FindingClassification: "major_nonconformity" | "minor_nonconformity" | "observation" | "opportunity" | "good_practice";
        /** FindingClose */
        FindingClose: {
            /** Note */
            note?: string | null;
        };
        /** FindingCreate */
        FindingCreate: {
            /** Title */
            title: string;
            /** Description */
            description: string;
            classification: components["schemas"]["FindingClassification"];
            /** Asset Id */
            asset_id?: number | null;
            /** Risk Id */
            risk_id?: number | null;
            /**
             * Annex A Control
             * @description Np. A.8.13
             */
            annex_a_control?: string | null;
        };
        /**
         * FindingPlan
         * @description Działanie korygujące (Risk Manager): co, kto odpowiada, do kiedy.
         */
        FindingPlan: {
            /** Corrective Action */
            corrective_action: string;
            /** Action Owner Id */
            action_owner_id: number;
            /** Action Due Date */
            action_due_date?: string | null;
        };
        /** FindingRead */
        FindingRead: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Description */
            description: string;
            classification: components["schemas"]["FindingClassification"];
            /**
             * Requires Action
             * @description Niezgodność: zamknięcie dopiero po działaniu korygującym
             */
            requires_action: boolean;
            status: components["schemas"]["FindingStatus"];
            /** Asset Id */
            asset_id: number | null;
            /** Asset Name */
            asset_name: string | null;
            /** Risk Id */
            risk_id: number | null;
            /** Risk Label */
            risk_label: string | null;
            /** Annex A Control */
            annex_a_control: string | null;
            /** Annex A Title */
            annex_a_title: string | null;
            /** Reported By Id */
            reported_by_id: number;
            /** Reported By Name */
            reported_by_name: string;
            /**
             * Reported At
             * Format: date-time
             */
            reported_at: string;
            /** Corrective Action */
            corrective_action: string | null;
            /** Action Owner Id */
            action_owner_id: number | null;
            /** Action Owner Name */
            action_owner_name: string | null;
            /** Action Due Date */
            action_due_date: string | null;
            /** Overdue */
            overdue: boolean;
            /** Action Planned By Name */
            action_planned_by_name: string | null;
            /** Response */
            response: string | null;
            /** Response By Name */
            response_by_name: string | null;
            /** Response On Behalf Of Name */
            response_on_behalf_of_name: string | null;
            /** Response At */
            response_at: string | null;
            /**
             * Review Note
             * @description Ostatnie odrzucenie wykonania przez audytora
             */
            review_note: string | null;
            /** Closed By Name */
            closed_by_name: string | null;
            /** Closed At */
            closed_at: string | null;
            /** Close Note */
            close_note: string | null;
            /**
             * Conflict Of Interest
             * @description Dla audytora: odpowiadał za powiązany obszar (np. był właścicielem aktywa)
             */
            conflict_of_interest?: string | null;
            /**
             * My Relation
             * @description reporter, action_owner, delegate
             */
            my_relation?: string[];
            /**
             * Can
             * @description Wskazówka dla UI (plan, report, close, reject)
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /** FindingReject */
        FindingReject: {
            /**
             * Note
             * @description Dlaczego wykonanie nie wystarcza
             */
            note: string;
        };
        /** FindingReport */
        FindingReport: {
            /**
             * Response
             * @description Co zrobiono i gdzie jest dowód
             */
            response: string;
        };
        /**
         * FindingStatus
         * @enum {string}
         */
        FindingStatus: "open" | "action_planned" | "action_done" | "closed";
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /**
         * Implementation
         * @description Stan wdrożenia kontroli, którą uznano za mającą zastosowanie.
         * @enum {string}
         */
        Implementation: "implemented" | "partially_implemented" | "planned" | "not_implemented";
        /** LecPoint */
        LecPoint: {
            /**
             * Loss
             * @description Kwota straty w roku (PLN)
             */
            loss: number;
            /**
             * Probability
             * @description Szansa, że strata w roku przekroczy tę kwotę
             */
            probability: number;
        };
        /**
         * LinkedRisk
         * @description Ryzyko postępowane tą kontrolą (plan mitygacji wskazuje kontrolę) – stan bieżący, nie z dnia wersji.
         */
        LinkedRisk: {
            /** Risk Id */
            risk_id: number;
            /** Asset Name */
            asset_name: string;
            /** Threat Name */
            threat_name: string;
            /** Plan Id */
            plan_id: number;
            /** Plan Title */
            plan_title: string;
            /** Plan Status */
            plan_status: string;
        };
        /** MatrixCellRead */
        MatrixCellRead: {
            /** Likelihood */
            likelihood: number;
            /** Impact */
            impact: number;
            /** Score */
            score: number;
            /**
             * Level
             * @enum {string}
             */
            level: "low" | "medium" | "high" | "critical";
            /** Above Appetite */
            above_appetite: boolean;
            /** Count */
            count: number;
        };
        /** MatrixRead */
        MatrixRead: {
            /**
             * Mode
             * @enum {string}
             */
            mode: "inherent" | "residual";
            /** Settings Version */
            settings_version: number | null;
            /** Appetite */
            appetite: number;
            /**
             * Cells
             * @description 25 komórek, wiersze od P = 5 do P = 1, w wierszu S od 1 do 5
             */
            cells: components["schemas"]["MatrixCellRead"][];
            /**
             * Not Assessed
             * @description Otwarte ryzyka bez oceny w tym trybie (np. bez oceny szczątkowej)
             */
            not_assessed: number;
        };
        /**
         * MeRead
         * @description Zalogowany użytkownik. `abilities` mówi UI, które operacje bez konkretnego obiektu są dostępne
         *     (np. przycisk „Dodaj aktywo”), żeby frontend nie powielał reguł ról.
         */
        MeRead: {
            /** Id */
            id: number;
            /** Email */
            email: string;
            /** Full Name */
            full_name: string;
            role: components["schemas"]["Role"];
            /** Is Active */
            is_active: boolean;
            /**
             * Must Change Password
             * @description Hasło nadane przez administratora – trzeba je zmienić
             */
            must_change_password: boolean;
            /**
             * Locked Until
             * @description Konto zablokowane po serii nieudanych logowań do tej chwili; odblokowuje je też reset hasła
             */
            locked_until: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * My Relation
             * @description self, gdy to Twoje konto
             */
            my_relation?: string[];
            /**
             * Can
             * @description Wskazówka dla UI (edit, change_role, change_active, reset_password, reset_keycloak_password, request_role)
             */
            can?: {
                [key: string]: boolean;
            };
            /**
             * Abilities
             * @description Wskazówka dla UI: list_assets, create_asset, assign_asset_owner, view_archived_assets, list_threats, create_threat, view_archived_threats, list_risks, create_risk, assess_risks, assign_risk_owner, list_plans, view_risk_settings, propose_risk_settings, list_delegations, create_delegation, delegate_for_others, list_findings, create_finding, download_risk_register, view_soa, edit_soa, download_soa, download_asset_register
             */
            abilities?: {
                [key: string]: boolean;
            };
        };
        /** PasswordChange */
        PasswordChange: {
            /** Current Password */
            current_password: string;
            /** New Password */
            new_password: string;
        };
        /** PasswordResetRequest */
        PasswordResetRequest: {
            /**
             * Reset Otp
             * @description Także nowe urządzenie TOTP (zgubiony telefon): usuwa obecne
             * @default false
             */
            reset_otp: boolean;
        };
        /** PasswordResetResult */
        PasswordResetResult: {
            /** Email */
            email: string;
            /**
             * Temporary Password
             * @description Pokazywane raz; Keycloak wymusi zmianę przy pierwszym logowaniu
             */
            temporary_password: string;
            /** Otp Reset */
            otp_reset: boolean;
        };
        /** PlanCancel */
        PlanCancel: {
            /**
             * Reason
             * @description Dlaczego zadanie nie będzie realizowane
             */
            reason: string;
        };
        /** PlanCreate */
        PlanCreate: {
            /** Title */
            title: string;
            /** Description */
            description?: string | null;
            /**
             * Annex A Control
             * @description Np. A.8.13
             */
            annex_a_control?: string | null;
            /** Responsible Id */
            responsible_id?: number | null;
            /** Due Date */
            due_date?: string | null;
        };
        /** PlanRead */
        PlanRead: {
            /** Id */
            id: number;
            /** Risk Id */
            risk_id: number;
            /** Asset Name */
            asset_name: string;
            /** Threat Name */
            threat_name: string;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** Annex A Control */
            annex_a_control: string | null;
            /** Annex A Title */
            annex_a_title: string | null;
            status: components["schemas"]["PlanStatus"];
            /** Responsible Id */
            responsible_id: number | null;
            /** Responsible Name */
            responsible_name: string | null;
            /** Due Date */
            due_date: string | null;
            /**
             * Overdue
             * @description Termin minął, a zadanie nie jest zweryfikowane
             */
            overdue: boolean;
            /** Completed At */
            completed_at: string | null;
            /** Created By Name */
            created_by_name: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Verification Exception
             * @description Wyjątek przy weryfikacji (np. no_independent_review)
             */
            verification_exception: string | null;
            /** Cancelled At */
            cancelled_at: string | null;
            /** Cancelled By Name */
            cancelled_by_name: string | null;
            /** Cancel Reason */
            cancel_reason: string | null;
            /**
             * My Relation
             * @description assignee, risk_owner, asset_owner
             */
            my_relation?: string[];
            /**
             * Can
             * @description Wskazówka dla UI (edit, start, submit, verify, reject, cancel). Zapis i tak autoryzuje się ponownie
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /**
         * PlanStatus
         * @description Cykl zadania: assigned → in_progress → submitted → verified; odrzucenie: submitted → rejected → in_progress.
         *     Zadanie niezakończone Risk Manager może anulować z uzasadnieniem (cancelled) – zostaje w historii.
         *
         *     „Po terminie” nie jest statusem: liczy się z daty, żeby nie wymagało zadania w tle.
         * @enum {string}
         */
        PlanStatus: "assigned" | "in_progress" | "submitted" | "verified" | "rejected" | "cancelled";
        /**
         * PlanUpdate
         * @description Częściowa aktualizacja (Risk Manager). null czyści pole opcjonalne.
         */
        PlanUpdate: {
            /** Title */
            title?: string | null;
            /** Description */
            description?: string | null;
            /**
             * Annex A Control
             * @description Np. A.8.13
             */
            annex_a_control?: string | null;
            /** Responsible Id */
            responsible_id?: number | null;
            /** Due Date */
            due_date?: string | null;
        };
        /**
         * ResponsibilitiesRead
         * @description Odpowiedzialności zalogowanego: relacje z obiektami, niezależne od roli.
         */
        ResponsibilitiesRead: {
            /** Asset Owner */
            asset_owner: components["schemas"]["ResponsibilityItem"][];
            /** Risk Owner */
            risk_owner: components["schemas"]["ResponsibilityItem"][];
            /** Assignee */
            assignee: components["schemas"]["ResponsibilityItem"][];
        };
        /**
         * Responsibility
         * @enum {string}
         */
        Responsibility: "asset_owner" | "risk_owner" | "assignee";
        /** ResponsibilityItem */
        ResponsibilityItem: {
            /** Type */
            type: string;
            /** Id */
            id: number;
            /** Name */
            name: string;
        };
        /** ReviewApprove */
        ReviewApprove: {
            /** Note */
            note?: string | null;
        };
        /** ReviewReject */
        ReviewReject: {
            /**
             * Note
             * @description Uzasadnienie odrzucenia (wymagane)
             */
            note: string;
        };
        /**
         * RiskClose
         * @description Zamknięcie ryzyka z powodem. Kto może i jakie warunki – zależy od powodu.
         */
        RiskClose: {
            reason: components["schemas"]["CloseReason"];
            /** Justification */
            justification: string;
            /**
             * Evidence
             * @description Opcjonalny dowód, np. link do dokumentu
             */
            evidence?: string | null;
        };
        /**
         * RiskCreate
         * @description Zgłoszenie (właściciel aktywa) albo rejestracja (Risk Manager).
         *
         *     Ocenę i właściciela ryzyka może podać od razu tylko Risk Manager; zgłoszenie bez oceny ma status `identified`.
         */
        RiskCreate: {
            /** Asset Id */
            asset_id: number;
            /** Threat Id */
            threat_id: number;
            /** Description */
            description?: string | null;
            /** Vulnerability */
            vulnerability?: string | null;
            /** Risk Owner Id */
            risk_owner_id?: number | null;
            assessment?: components["schemas"]["AssessmentCreate"] | null;
        };
        /** RiskRead */
        RiskRead: {
            /** Id */
            id: number;
            /** Asset Id */
            asset_id: number;
            /** Asset Name */
            asset_name: string;
            /** Asset Criticality */
            asset_criticality: number;
            /**
             * Suggested Impact
             * @description Podpowiedź skutku z krytyczności aktywa (1→1, 2→3, 3→5)
             */
            suggested_impact: number;
            /** Threat Id */
            threat_id: number;
            /** Threat Code */
            threat_code: string | null;
            /** Threat Name */
            threat_name: string;
            /** Description */
            description: string | null;
            /** Vulnerability */
            vulnerability: string | null;
            /** Likelihood */
            likelihood: number | null;
            /** Impact */
            impact: number | null;
            /**
             * Score
             * @description P × S; null, dopóki ryzyko nie zostało ocenione
             */
            score: number | null;
            /** Level */
            level: ("low" | "medium" | "high" | "critical") | null;
            /**
             * Above Appetite
             * @description Wynik większy od obowiązującego apetytu; null przed oceną
             */
            above_appetite: boolean | null;
            /** Residual Likelihood */
            residual_likelihood: number | null;
            /** Residual Impact */
            residual_impact: number | null;
            /** Residual Score */
            residual_score: number | null;
            /** Residual Level */
            residual_level: ("low" | "medium" | "high" | "critical") | null;
            /**
             * Assessed At
             * @description Data ostatniej oceny
             */
            assessed_at: string | null;
            /**
             * Next Review On
             * @description Termin następnego przeglądu (ponownej oceny)
             */
            next_review_on: string | null;
            /**
             * Review Due
             * @description Otwarte ryzyko, którego termin przeglądu minął albo przypada dziś
             */
            review_due: boolean;
            proposed_treatment: components["schemas"]["TreatmentStrategy"] | null;
            treatment: components["schemas"]["TreatmentStrategy"] | null;
            status: components["schemas"]["RiskStatus"];
            /** Risk Owner Id */
            risk_owner_id: number | null;
            /** Risk Owner Name */
            risk_owner_name: string | null;
            /** Reported By Id */
            reported_by_id: number | null;
            /** Reported By Name */
            reported_by_name: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            close_reason: components["schemas"]["CloseReason"] | null;
            /** Closed At */
            closed_at: string | null;
            /** Closed By Name */
            closed_by_name: string | null;
            /**
             * Closed On Behalf Of Name
             * @description Zamknięcie przez zastępcę – w czyim imieniu
             */
            closed_on_behalf_of_name?: string | null;
            /** Close Justification */
            close_justification: string | null;
            /** Close Evidence */
            close_evidence: string | null;
            /**
             * Acceptance Id
             * @description Bieżąca akceptacja (oczekująca, ważna, do przeglądu)
             */
            acceptance_id?: number | null;
            acceptance_status?: components["schemas"]["AcceptanceStatus"] | null;
            /** Acceptance Valid Until */
            acceptance_valid_until?: string | null;
            /**
             * Close Blockers
             * @description Niespełnione warunki zamknięcia dla każdego powodu (pusta lista = warunki spełnione)
             */
            close_blockers?: {
                [key: string]: string[];
            };
            /**
             * My Relation
             * @description asset_owner, risk_owner
             */
            my_relation?: string[];
            /**
             * Can
             * @description Wskazówka dla UI (assess, edit, assign_owner, choose_treatment, add_plan, close_no_longer_exists, close_reduced). Zapis i tak autoryzuje się ponownie
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /**
         * RiskStatus
         * @enum {string}
         */
        RiskStatus: "identified" | "assessed" | "treating" | "accepted" | "closed";
        /**
         * RiskUpdate
         * @description Częściowa aktualizacja (Risk Manager). null czyści pole. Ocenę zmienia się przez /assessments.
         */
        RiskUpdate: {
            /** Description */
            description?: string | null;
            /** Vulnerability */
            vulnerability?: string | null;
            proposed_treatment?: components["schemas"]["TreatmentStrategy"] | null;
            /** Risk Owner Id */
            risk_owner_id?: number | null;
        };
        /**
         * Role
         * @enum {string}
         */
        Role: "admin" | "risk_manager" | "employee" | "board" | "auditor";
        /** RoleRequestApprove */
        RoleRequestApprove: {
            /** Note */
            note?: string | null;
            /**
             * Governance Exception
             * @description Jednoosobowy zarząd rozpatruje wniosek dotyczący siebie; wymaga uzasadnienia w `note`
             * @default false
             */
            governance_exception: boolean;
        };
        /** RoleRequestCreate */
        RoleRequestCreate: {
            /** User Id */
            user_id: number;
            /** @description Rola uprzywilejowana: admin, risk_manager, board albo auditor */
            role: components["schemas"]["Role"];
            /**
             * Justification
             * @description Uzasadnienie biznesowe wniosku
             */
            justification: string;
        };
        /** RoleRequestRead */
        RoleRequestRead: {
            /** Id */
            id: number;
            /** User Id */
            user_id: number;
            /** User Name */
            user_name: string;
            /**
             * User Email
             * @description Jednoznacznie identyfikuje osobę; imię i nazwisko mogą się powtarzać
             */
            user_email: string;
            requested_role: components["schemas"]["Role"];
            previous_role: components["schemas"]["Role"];
            /** Justification */
            justification: string;
            status: components["schemas"]["RoleRequestStatus"];
            /** Requested By Id */
            requested_by_id: number;
            /** Requested By Name */
            requested_by_name: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Decided By Id */
            decided_by_id: number | null;
            /** Decided By Name */
            decided_by_name: string | null;
            /** Decided At */
            decided_at: string | null;
            /** Decision Note */
            decision_note: string | null;
            /** Governance Exception */
            governance_exception: boolean;
            /**
             * Warnings
             * @description Ostrzeżenia dla rozpatrującego, np. o przekroczeniu zalecanej liczby administratorów
             */
            warnings?: string[];
            /**
             * My Relation
             * @description subject, gdy wniosek dotyczy Ciebie
             */
            my_relation?: string[];
            /**
             * Can
             * @description Wskazówka dla UI (decide)
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /** RoleRequestReject */
        RoleRequestReject: {
            /**
             * Note
             * @description Uzasadnienie odrzucenia
             */
            note: string;
            /**
             * Governance Exception
             * @default false
             */
            governance_exception: boolean;
        };
        /**
         * RoleRequestStatus
         * @enum {string}
         */
        RoleRequestStatus: "pending" | "approved" | "rejected";
        /** SettingsDecision */
        SettingsDecision: {
            /** Note */
            note?: string | null;
        };
        /**
         * SettingsProposal
         * @description Wniosek Risk Managera o nową wersję apetytu i progów. Zatwierdza zarząd.
         */
        SettingsProposal: {
            /**
             * Appetite
             * @description Najwyższy akceptowalny wynik; ryzyko z większym wynikiem jest ponad apetytem
             */
            appetite: number;
            /**
             * Low Max
             * @description Wynik P × S (1–25)
             */
            low_max: number;
            /**
             * Medium Max
             * @description Wynik P × S (1–25)
             */
            medium_max: number;
            /**
             * High Max
             * @description Wynik P × S (1–25)
             */
            high_max: number;
            /** Justification */
            justification: string;
        };
        /** SettingsRead */
        SettingsRead: {
            /** Id */
            id: number;
            /**
             * Version
             * @description Numer wersji; tylko zatwierdzone mają numer
             */
            version: number | null;
            /** Appetite */
            appetite: number;
            /** Low Max */
            low_max: number;
            /** Medium Max */
            medium_max: number;
            /** High Max */
            high_max: number;
            /** Justification */
            justification: string;
            status: components["schemas"]["SettingsStatus"];
            /**
             * Current
             * @description Obowiązująca wersja
             */
            current: boolean;
            /** Requested By Name */
            requested_by_name: string | null;
            /**
             * Requested At
             * Format: date-time
             */
            requested_at: string;
            /** Decided By Name */
            decided_by_name: string | null;
            /**
             * Decided At
             * @description Po zatwierdzeniu: data, od której wersja obowiązuje
             */
            decided_at: string | null;
            /** Decision Note */
            decision_note: string | null;
            /**
             * Can
             * @description Wskazówka dla UI (approve, reject)
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /** SettingsRejection */
        SettingsRejection: {
            /**
             * Note
             * @description Uzasadnienie odrzucenia (wymagane)
             */
            note: string;
        };
        /**
         * SettingsStatus
         * @enum {string}
         */
        SettingsStatus: "pending" | "approved" | "rejected";
        /** SoaCounts */
        SoaCounts: {
            /** Applicable */
            applicable: number;
            /** Excluded */
            excluded: number;
            /** Implemented */
            implemented: number;
            /** Partially Implemented */
            partially_implemented: number;
            /** Planned */
            planned: number;
            /** Not Implemented */
            not_implemented: number;
            /**
             * Incomplete
             * @description Pozycje bez uzasadnienia albo stanu wdrożenia (blokują wysłanie)
             */
            incomplete: number;
        };
        /** SoaDecision */
        SoaDecision: {
            /** Note */
            note?: string | null;
        };
        /** SoaRejection */
        SoaRejection: {
            /**
             * Note
             * @description Uzasadnienie odrzucenia (wymagane)
             */
            note: string;
        };
        /**
         * SoaStatus
         * @description draft → pending → approved | rejected. Po odrzuceniu RM zakłada nową wersję roboczą (kopię odrzuconej).
         * @enum {string}
         */
        SoaStatus: "draft" | "pending" | "approved" | "rejected";
        /** SoaSubmit */
        SoaSubmit: {
            /**
             * Change Summary
             * @description Co zmieniono względem poprzedniej wersji (dla zarządu)
             */
            change_summary: string;
        };
        /** SoaVersionDetail */
        SoaVersionDetail: {
            /** Id */
            id: number;
            /**
             * Version
             * @description Numer nadawany przy zatwierdzeniu
             */
            version: number | null;
            status: components["schemas"]["SoaStatus"];
            /**
             * Current
             * @description Obowiązująca wersja (ostatnia zatwierdzona)
             */
            current: boolean;
            /** Change Summary */
            change_summary: string | null;
            /** Created By Name */
            created_by_name: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Submitted By Name */
            submitted_by_name: string | null;
            /** Submitted At */
            submitted_at: string | null;
            /** Decided By Name */
            decided_by_name: string | null;
            /** Decided At */
            decided_at: string | null;
            /** Decision Note */
            decision_note: string | null;
            counts: components["schemas"]["SoaCounts"];
            /**
             * Can
             * @description Wskazówka dla UI (edit, submit, approve, reject)
             */
            can?: {
                [key: string]: boolean;
            };
            /** Entries */
            entries: components["schemas"]["EntryRead"][];
        };
        /** SoaVersionRead */
        SoaVersionRead: {
            /** Id */
            id: number;
            /**
             * Version
             * @description Numer nadawany przy zatwierdzeniu
             */
            version: number | null;
            status: components["schemas"]["SoaStatus"];
            /**
             * Current
             * @description Obowiązująca wersja (ostatnia zatwierdzona)
             */
            current: boolean;
            /** Change Summary */
            change_summary: string | null;
            /** Created By Name */
            created_by_name: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Submitted By Name */
            submitted_by_name: string | null;
            /** Submitted At */
            submitted_at: string | null;
            /** Decided By Name */
            decided_by_name: string | null;
            /** Decided At */
            decided_at: string | null;
            /** Decision Note */
            decision_note: string | null;
            counts: components["schemas"]["SoaCounts"];
            /**
             * Can
             * @description Wskazówka dla UI (edit, submit, approve, reject)
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /** SubmissionCreate */
        SubmissionCreate: {
            /**
             * Evidence
             * @description Co zrobiono i gdzie jest dowód (np. link do raportu)
             */
            evidence: string;
        };
        /**
         * SubmissionDecision
         * @enum {string}
         */
        SubmissionDecision: "verified" | "rejected";
        /** SubmissionRead */
        SubmissionRead: {
            /** Id */
            id: number;
            /** Evidence */
            evidence: string;
            /** Submitted By Id */
            submitted_by_id: number;
            /** Submitted By Name */
            submitted_by_name: string;
            /**
             * Submitted At
             * Format: date-time
             */
            submitted_at: string;
            decision: components["schemas"]["SubmissionDecision"] | null;
            /** Decided By Id */
            decided_by_id: number | null;
            /** Decided By Name */
            decided_by_name: string | null;
            /** Decided At */
            decided_at: string | null;
            /** Decision Note */
            decision_note: string | null;
            /**
             * On Behalf Of Name
             * @description Zgłoszenie przez zastępcę – w czyim imieniu
             */
            on_behalf_of_name?: string | null;
            /**
             * Exception
             * @description np. no_independent_review – wyjątek od rozdziału obowiązków
             */
            exception: string | null;
        };
        /** ThreatCreate */
        ThreatCreate: {
            /** Code */
            code?: string | null;
            /** Name */
            name: string;
            /** Description */
            description?: string | null;
            source: components["schemas"]["ThreatSource"];
        };
        /** ThreatRead */
        ThreatRead: {
            /** Code */
            code?: string | null;
            /** Name */
            name: string;
            /** Description */
            description?: string | null;
            source: components["schemas"]["ThreatSource"];
            /** Id */
            id: number;
            /** Archived At */
            archived_at: string | null;
            /** My Relation */
            my_relation?: string[];
            /**
             * Can
             * @description Wskazówka dla UI (edit, archive, restore)
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /**
         * ThreatSource
         * @enum {string}
         */
        ThreatSource: "human_deliberate" | "human_accidental" | "technical" | "environmental";
        /**
         * ThreatUpdate
         * @description Częściowa aktualizacja, jak w AssetUpdate.
         */
        ThreatUpdate: {
            /** Code */
            code?: string | null;
            /** Name */
            name?: string | null;
            /** Description */
            description?: string | null;
            source?: components["schemas"]["ThreatSource"] | null;
        };
        /** Token */
        Token: {
            /** Access Token */
            access_token: string;
            /**
             * Token Type
             * @default bearer
             */
            token_type: string;
            /**
             * Expires In
             * @description Ważność tokenu w sekundach
             */
            expires_in: number;
        };
        /**
         * TreatmentChoice
         * @description Decyzja właściciela ryzyka o strategii postępowania.
         */
        TreatmentChoice: {
            treatment: components["schemas"]["TreatmentStrategy"];
        };
        /**
         * TreatmentStrategy
         * @enum {string}
         */
        TreatmentStrategy: "mitigate" | "accept" | "transfer" | "avoid";
        /** UserCreate */
        UserCreate: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Full Name */
            full_name: string;
            role: components["schemas"]["Role"];
            /** Password */
            password?: string | null;
        };
        /**
         * UserDirectoryEntry
         * @description Katalog osób dla wszystkich zalogowanych: bez dat i, poza osobami przypisującymi odpowiedzialności,
         *     bez e-maili (minimalizacja danych).
         */
        UserDirectoryEntry: {
            /** Id */
            id: number;
            /** Full Name */
            full_name: string;
            role: components["schemas"]["Role"];
            /** Is Active */
            is_active: boolean;
            /**
             * Email
             * @description Tylko dla osób, które przekazują odpowiedzialności (wyznaczają właścicieli albo zastępcę): unikalny klucz, żeby nie pomylić osób o tym samym imieniu i nazwisku. Dla pozostałych null
             */
            email?: string | null;
            /**
             * Eligible For
             * @description Odpowiedzialności, które ta osoba może pełnić (np. asset_owner)
             */
            readonly eligible_for: components["schemas"]["Responsibility"][];
        };
        /** UserRead */
        UserRead: {
            /** Id */
            id: number;
            /** Email */
            email: string;
            /** Full Name */
            full_name: string;
            role: components["schemas"]["Role"];
            /** Is Active */
            is_active: boolean;
            /**
             * Must Change Password
             * @description Hasło nadane przez administratora – trzeba je zmienić
             */
            must_change_password: boolean;
            /**
             * Locked Until
             * @description Konto zablokowane po serii nieudanych logowań do tej chwili; odblokowuje je też reset hasła
             */
            locked_until: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * My Relation
             * @description self, gdy to Twoje konto
             */
            my_relation?: string[];
            /**
             * Can
             * @description Wskazówka dla UI (edit, change_role, change_active, reset_password, reset_keycloak_password, request_role)
             */
            can?: {
                [key: string]: boolean;
            };
        };
        /**
         * UserUpdate
         * @description Częściowa aktualizacja. Zamiast usuwać konto, ustaw is_active = false.
         */
        UserUpdate: {
            /** Full Name */
            full_name?: string | null;
            role?: components["schemas"]["Role"] | null;
            /** Is Active */
            is_active?: boolean | null;
            /** Password */
            password?: string | null;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /** VulnerabilityRead */
        VulnerabilityRead: {
            /** Osv Id */
            osv_id: string;
            /**
             * Cve Ids
             * @description Identyfikatory CVE z aliasów OSV
             */
            cve_ids: string[];
            /** Summary */
            summary: string | null;
            /** Severity Level */
            severity_level: ("low" | "medium" | "high" | "critical") | null;
            /**
             * Cvss Score
             * @description Wynik bazowy CVSS v3 (0–10) policzony z wektora
             */
            cvss_score: number | null;
            /**
             * Fixed Versions
             * @description Wersje tego pakietu z poprawką
             */
            fixed_versions: string[];
            /**
             * Url
             * @description Opis w OSV.dev
             */
            url: string;
            /**
             * Detected At
             * Format: date-time
             */
            detected_at: string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    login_api_v1_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/x-www-form-urlencoded": components["schemas"]["Body_login_api_v1_auth_login_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Token"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    auth_config_api_v1_auth_config_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthConfig"];
                };
            };
        };
    };
    me_api_v1_auth_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeRead"];
                };
            };
        };
    };
    change_password_api_v1_auth_change_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasswordChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    my_responsibilities_api_v1_auth_me_responsibilities_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ResponsibilitiesRead"];
                };
            };
        };
    };
    list_users_api_v1_users_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserRead"][];
                };
            };
        };
    };
    create_user_api_v1_users_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UserCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    user_directory_api_v1_users_directory_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserDirectoryEntry"][];
                };
            };
        };
    };
    get_user_api_v1_users__user_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                user_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_user_api_v1_users__user_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                user_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UserUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_keycloak_password_api_v1_users__user_id__password_reset_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                user_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasswordResetRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PasswordResetResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_role_requests_api_v1_role_requests_get: {
        parameters: {
            query?: {
                status?: components["schemas"]["RoleRequestStatus"] | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoleRequestRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_role_request_api_v1_role_requests_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoleRequestCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoleRequestRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approve_role_request_api_v1_role_requests__request_id__approve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                request_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoleRequestApprove"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoleRequestRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reject_role_request_api_v1_role_requests__request_id__reject_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                request_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoleRequestReject"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoleRequestRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_delegations_api_v1_delegations_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DelegationRead"][];
                };
            };
        };
    };
    create_delegation_api_v1_delegations_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DelegationCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DelegationRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_delegation_api_v1_delegations__delegation_id__revoke_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                delegation_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DelegationRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_assets_api_v1_assets_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
                asset_type?: components["schemas"]["AssetType"] | null;
                classification?: components["schemas"]["Classification"] | null;
                /** @description Fragment nazwy lub lokalizacji */
                q?: string | null;
                /** @description Tylko aktywa, których jestem właścicielem */
                mine?: boolean;
                sort?: "name" | "-name" | "asset_type" | "-asset_type" | "classification" | "-classification" | "criticality" | "-criticality" | "created_at" | "-created_at";
                skip?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    /** @description Liczba wszystkich pasujących rekordów (przed `skip` / `limit`) */
                    "X-Total-Count"?: number;
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssetRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_asset_api_v1_assets_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AssetCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssetRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_asset_api_v1_assets__asset_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssetRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_asset_api_v1_assets__asset_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AssetUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssetRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_asset_api_v1_assets__asset_id__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssetRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_asset_api_v1_assets__asset_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssetRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_dependency_api_v1_assets__asset_id__dependencies_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DependencyCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssetRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_dependency_api_v1_assets__asset_id__dependencies__primary_asset_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
                primary_asset_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssetRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_components_api_v1_assets__asset_id__components_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ComponentRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_component_api_v1_assets__asset_id__components_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ComponentCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ComponentRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    scan_components_api_v1_assets__asset_id__components_scan_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ComponentRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_component_api_v1_assets__asset_id__components__component_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
                component_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_component_api_v1_assets__asset_id__components__component_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                asset_id: number;
                component_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ComponentUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ComponentRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_threats_api_v1_threats_get: {
        parameters: {
            query?: {
                source?: components["schemas"]["ThreatSource"] | null;
                include_archived?: boolean;
                /** @description Fragment kodu, nazwy lub opisu */
                q?: string | null;
                sort?: "code" | "-code" | "name" | "-name" | "source" | "-source";
                skip?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    /** @description Liczba wszystkich pasujących rekordów (przed `skip` / `limit`) */
                    "X-Total-Count"?: number;
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ThreatRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_threat_api_v1_threats_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ThreatCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ThreatRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_threat_api_v1_threats__threat_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                threat_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ThreatRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_threat_api_v1_threats__threat_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                threat_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ThreatUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ThreatRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_threat_api_v1_threats__threat_id__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                threat_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ThreatRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_threat_api_v1_threats__threat_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                threat_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ThreatRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_risks_api_v1_risks_get: {
        parameters: {
            query?: {
                asset_id?: number | null;
                threat_id?: number | null;
                status?: components["schemas"]["RiskStatus"] | null;
                level?: ("low" | "medium" | "high" | "critical") | null;
                risk_owner_id?: number | null;
                /** @description false = tylko nieocenione (czekają na Risk Managera) */
                assessed?: boolean | null;
                /** @description Fragment nazwy aktywa, zagrożenia lub kodu */
                q?: string | null;
                /** @description Tylko ryzyka, w których mam odpowiedzialność */
                mine?: boolean;
                /** @description Komórka macierzy (razem z `impact`) */
                likelihood?: number | null;
                impact?: number | null;
                /** @description Komórka macierzy ocen szczątkowych zamiast nieodłącznych */
                residual?: boolean;
                /** @description true = otwarte ryzyka z terminem przeglądu dziś lub wcześniej */
                review_due?: boolean | null;
                sort?: "id" | "-id" | "asset" | "-asset" | "score" | "-score" | "residual_score" | "-residual_score" | "status" | "-status" | "risk_owner" | "-risk_owner" | "next_review" | "-next_review";
                skip?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    /** @description Liczba wszystkich pasujących rekordów (przed `skip` / `limit`) */
                    "X-Total-Count"?: number;
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RiskRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_risk_api_v1_risks_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RiskCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RiskRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    risk_matrix_api_v1_risks_matrix_get: {
        parameters: {
            query?: {
                mode?: "inherent" | "residual";
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MatrixRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_risk_api_v1_risks__risk_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RiskRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_risk_api_v1_risks__risk_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RiskUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RiskRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    fair_history_api_v1_risks__risk_id__fair_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FairRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    fair_run_api_v1_risks__risk_id__fair_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FairCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FairRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_assessments_api_v1_risks__risk_id__assessments_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssessmentRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    assess_risk_api_v1_risks__risk_id__assessments_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AssessmentCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RiskRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    choose_treatment_api_v1_risks__risk_id__treatment_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TreatmentChoice"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RiskRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    close_risk_api_v1_risks__risk_id__close_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RiskClose"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RiskRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_plan_api_v1_risks__risk_id__plans_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PlanCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    risk_acceptances_api_v1_risks__risk_id__acceptances_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AcceptanceRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    request_acceptance_api_v1_risks__risk_id__acceptances_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                risk_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AcceptanceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AcceptanceRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    annex_a_controls_api_v1_plans_annex_a_controls_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnnexAControlRead"][];
                };
            };
        };
    };
    list_plans_api_v1_plans_get: {
        parameters: {
            query?: {
                risk_id?: number | null;
                responsible_id?: number | null;
                status?: components["schemas"]["PlanStatus"] | null;
                overdue?: boolean | null;
                /** @description Bez zadań zweryfikowanych i anulowanych */
                open_only?: boolean;
                /** @description Fragment tytułu, aktywa, zagrożenia lub kontroli */
                q?: string | null;
                /** @description Tylko zadania, których jestem wykonawcą */
                mine?: boolean;
                sort?: "title" | "-title" | "asset" | "-asset" | "due_date" | "-due_date" | "status" | "-status" | "responsible" | "-responsible";
                skip?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    /** @description Liczba wszystkich pasujących rekordów (przed `skip` / `limit`) */
                    "X-Total-Count"?: number;
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_plan_api_v1_plans__plan_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_plan_api_v1_plans__plan_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PlanUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_plan_api_v1_plans__plan_id__start_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_submissions_api_v1_plans__plan_id__submissions_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubmissionRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    submit_plan_api_v1_plans__plan_id__submissions_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SubmissionCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    verify_plan_api_v1_plans__plan_id__verify_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReviewApprove"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reject_plan_api_v1_plans__plan_id__reject_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReviewReject"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_plan_api_v1_plans__plan_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PlanCancel"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    current_settings_api_v1_risk_settings_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SettingsRead"];
                };
            };
        };
    };
    settings_versions_api_v1_risk_settings_versions_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SettingsRead"][];
                };
            };
        };
    };
    propose_settings_api_v1_risk_settings_versions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SettingsProposal"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SettingsRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approve_settings_api_v1_risk_settings_versions__settings_id__approve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                settings_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SettingsDecision"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SettingsRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reject_settings_api_v1_risk_settings_versions__settings_id__reject_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                settings_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SettingsRejection"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SettingsRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_acceptances_api_v1_acceptances_get: {
        parameters: {
            query?: {
                status?: components["schemas"]["AcceptanceStatus"] | null;
                exception_only?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AcceptanceRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approve_acceptance_api_v1_acceptances__acceptance_id__approve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                acceptance_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AcceptanceApprove"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AcceptanceRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reject_acceptance_api_v1_acceptances__acceptance_id__reject_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                acceptance_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AcceptanceReject"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AcceptanceRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_acceptance_api_v1_acceptances__acceptance_id__revoke_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                acceptance_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AcceptanceRevoke"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AcceptanceRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    dashboard_fair_api_v1_dashboard_fair_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FairSummary"];
                };
            };
        };
    };
    dashboard_summary_api_v1_dashboard_summary_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DashboardSummary"];
                };
            };
        };
    };
    list_audit_log_api_v1_audit_log_get: {
        parameters: {
            query?: {
                entity_type?: string | null;
                entity_id?: number | null;
                actor_id?: number | null;
                skip?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuditLogRead"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    verify_audit_log_api_v1_audit_log_verify_get: {
        parameters: {
            query?: {
                checkpoint_entry_id?: number | null;
                checkpoint_hash?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuditVerifyRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_checkpoints_api_v1_audit_log_checkpoints_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckpointRead"][];
                };
            };
        };
    };
    download_checkpoint_api_v1_audit_log_checkpoints__checkpoint_id___kind__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                checkpoint_id: number;
                kind: "json" | "tsr";
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                    "application/timestamp-reply": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_findings_api_v1_findings_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingRead"][];
                };
            };
        };
    };
    create_finding_api_v1_findings_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FindingCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_finding_api_v1_findings__finding_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    plan_finding_api_v1_findings__finding_id__action_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FindingPlan"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    report_finding_api_v1_findings__finding_id__done_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FindingReport"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    close_finding_api_v1_findings__finding_id__close_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FindingClose"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reject_finding_api_v1_findings__finding_id__reject_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                finding_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FindingReject"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FindingRead"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    risk_register_api_v1_reports_risk_register_pdf_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Plik PDF */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/pdf": unknown;
                };
            };
        };
    };
    risk_register_csv_api_v1_reports_risk_register_csv_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Plik CSV (UTF-8 z BOM, separator średnik – pod Excela) */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/csv": unknown;
                };
            };
        };
    };
    asset_register_api_v1_reports_asset_register_pdf_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Plik PDF */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/pdf": unknown;
                };
            };
        };
    };
    asset_register_csv_api_v1_reports_asset_register_csv_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Plik CSV (UTF-8 z BOM, separator średnik – pod Excela) */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/csv": unknown;
                };
            };
        };
    };
    soa_api_v1_reports_soa_pdf_get: {
        parameters: {
            query?: {
                /** @description Wersja deklaracji; domyślnie obowiązująca */
                version_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Plik PDF */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/pdf": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_versions_api_v1_soa_versions_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SoaVersionRead"][];
                };
            };
        };
    };
    create_draft_api_v1_soa_versions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SoaVersionDetail"];
                };
            };
        };
    };
    get_version_api_v1_soa_versions__version_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SoaVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_entry_api_v1_soa_versions__version_id__entries__control_code__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: number;
                control_code: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EntryUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SoaVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    submit_api_v1_soa_versions__version_id__submit_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SoaSubmit"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SoaVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approve_api_v1_soa_versions__version_id__approve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SoaDecision"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SoaVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reject_api_v1_soa_versions__version_id__reject_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SoaRejection"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SoaVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    health_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
}
