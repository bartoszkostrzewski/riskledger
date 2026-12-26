"""Strażnik architektury: czysta logika nie zależy od ORM ani od warstwy HTTP.

Analizujemy importy w kodzie źródłowym (ast), więc test nie wymaga dodatkowych bibliotek.
"""
import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"

# Pliki i pakiety, które mają być czyste (testowalne bez bazy i bez FastAPI).
PURE = [
    "permissions",
    "identity/roles.py",
    "identity/mfa.py",
    "identity/security.py",
    "identity/lockout.py",
    "risks/scoring.py",
    "risks/annex_a.py",
    "risks/workflow.py",
    "audit/diff.py",
    "audit/chain.py",
    "audit/finding_rules.py",
    "reports/labels.py",
    "reports/svg.py",
    "core/listing.py",
    "assets/cvss.py",
    "risks/fair.py",
    "assets/inheritance.py",
    "reports/csv_export.py",
    "audit/timestamp.py",
]
FORBIDDEN = ("sqlalchemy", "fastapi", "starlette", "alembic")


def _pure_files() -> list[Path]:
    files: list[Path] = []
    for entry in PURE:
        path = APP / entry
        if path.is_dir():
            files.extend(sorted(path.rglob("*.py")))
        elif path.exists():
            files.append(path)
    return files


def _module_name(path: Path) -> str:
    rel = path.relative_to(APP.parent).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


PURE_MODULES = {_module_name(p) for p in _pure_files()}


def test_pure_list_points_to_existing_files():
    """Po zmianie nazwy pliku stary wpis w PURE po cichu wyłączyłby sprawdzanie – dlatego pilnujemy listy."""
    missing = [entry for entry in PURE if not (APP / entry).exists()]
    assert not missing, f"Nieistniejące wpisy w PURE: {missing}"


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
            # „from app.identity import security” importuje moduł app.identity.security
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


@pytest.mark.parametrize("path", _pure_files(), ids=lambda p: str(p.relative_to(APP)))
def test_pure_module_has_no_framework_imports(path):
    bad = sorted(n for n in _imports(path) if n.split(".")[0] in FORBIDDEN)
    assert not bad, f"{path.name} importuje {bad}"


@pytest.mark.parametrize("path", _pure_files(), ids=lambda p: str(p.relative_to(APP)))
def test_pure_module_imports_only_pure_app_modules(path):
    app_imports = {n for n in _imports(path) if n == "app" or n.startswith("app.")}
    # Import pakietu nadrzędnego („from app.identity import security”) jest w porządku, liczy się moduł docelowy.
    def ok(name: str) -> bool:
        return (
            name in PURE_MODULES
            or name.rsplit(".", 1)[0] in PURE_MODULES             # „from czysty_moduł import Klasa”
            or any(m.startswith(name + ".") for m in PURE_MODULES)  # pakiet nadrzędny
        )

    impure = sorted(n for n in app_imports if not ok(n))
    assert not impure, f"{path.name} importuje nieczyste moduły aplikacji: {impure}"


def test_routers_have_no_role_checks():
    """Uprawnienia sprawdza silnik w app/permissions, a nie routery."""
    offenders = []
    for router in APP.rglob("router*.py"):
        source = router.read_text(encoding="utf-8")
        if "Role." in source or "require_roles" in source or ".role ==" in source:
            offenders.append(str(router.relative_to(APP)))
    assert not offenders, f"Logika ról w routerach: {offenders}"
