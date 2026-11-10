"""Role użytkowników wg przyjętego modelu ról – czysty moduł, z którego korzysta też silnik uprawnień.

Jedna rola na konto. Odpowiedzialności (właściciel aktywa, właściciel ryzyka, wykonawca zadania)
to relacje z obiektami, a nie role: patrz app/permissions/responsibilities.py.
"""
import enum


class Role(str, enum.Enum):
    ADMIN = "admin"                # konta i dostęp; bez danych biznesowych
    RISK_MANAGER = "risk_manager"  # 2. linia: ocena ryzyka, plany, weryfikacja
    EMPLOYEE = "employee"          # 1. linia: kierownicy i specjaliści (dawniej asset_owner)
    BOARD = "board"                # decyzje: apetyt, SoA, akceptacja ponad apetytem, wnioski o role
    AUDITOR = "auditor"            # 3. linia: odczyt wszystkiego, jedyny czyta audit log


ROLE_LABEL: dict[Role, str] = {
    Role.ADMIN: "Administrator",
    Role.RISK_MANAGER: "Risk Manager",
    Role.EMPLOYEE: "Pracownik",
    Role.BOARD: "Zarząd",
    Role.AUDITOR: "Audytor",
}

# Role biznesowe widzą dane GRC; admin zarządza wyłącznie kontami.
BUSINESS_ROLES: frozenset[Role] = frozenset({Role.RISK_MANAGER, Role.EMPLOYEE, Role.BOARD, Role.AUDITOR})

# Role uprzywilejowane nadaje się wyłącznie przez wniosek zatwierdzany przez członka zarządu.
# Admin też: inaczej administrator mógłby sam tworzyć kolejne konta administracyjne bez niczyjej zgody.
# Bezpośrednio nadaje się tylko rolę Pracownik. Wyjątek: create-admin w CLI (pierwsze konto, awaria).
PRIVILEGED_ROLES: frozenset[Role] = frozenset({Role.ADMIN, Role.RISK_MANAGER, Role.BOARD, Role.AUDITOR})

# Konta administratora to konta uprzywilejowane: im mniej, tym mniejsza powierzchnia ataku (ISO 27001 A.8.2).
# To zalecenie, a nie blokada – trzecie konto bywa potrzebne (np. na czas przekazania obowiązków).
MAX_RECOMMENDED_ADMINS = 2


def admin_limit_warning(active_admins_after: int) -> str | None:
    """Ostrzeżenie, gdy po zmianie aktywnych kont administratora byłoby więcej niż zalecane."""
    if active_admins_after <= MAX_RECOMMENDED_ADMINS:
        return None
    return (
        f"Po tej zmianie w systemie będzie {active_admins_after} aktywnych kont administratora "
        f"(zalecane najwyżej {MAX_RECOMMENDED_ADMINS}). Rozważ dezaktywację konta, które nie jest już potrzebne"
    )
