"""Narzędzia administracyjne uruchamiane z wiersza poleceń.

    docker compose exec backend python -m app.cli create-admin --email admin@firma.pl --name "Anna Nowak"
    docker compose exec backend python -m app.cli create-board-member --email prezes@firma.pl --name "Jan Kowalski"
    docker compose exec backend python -m app.cli seed-threats
    docker compose exec backend python -m app.cli audit-checkpoint [--timestamp]
    docker compose exec backend python -m app.cli restore-board-member --email prezes@firma.pl
    docker compose exec backend python -m app.cli keycloak-provision [--dry-run]

Hasło jest pobierane interaktywnie (nie trafia do historii poleceń) albo ze zmiennej
RISKLEDGER_ADMIN_PASSWORD, gdy potrzebny jest tryb nieinteraktywny (np. skrypt).
"""
import argparse
import json
import sys

from app.cli.commands import (
    audit_checkpoint, create_admin, create_board_member, read_password, restore_board_member, seed_threats,
)
from app.core.database import SessionLocal
from app.identity.role_requests import active_admin_count
from app.identity.roles import admin_limit_warning

ACCOUNT_COMMANDS = {
    "create-admin": (create_admin, "Utwórz konto administratora", "administratora"),
    "create-board-member": (create_board_member, "Utwórz pierwszego członka zarządu", "członka zarządu"),
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, (_, help_text, _) in ACCOUNT_COMMANDS.items():
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--email", required=True)
        p.add_argument("--name", required=True, help="Imię i nazwisko")
    restore = sub.add_parser("restore-board-member",
                             help="Awaryjnie nadaj rolę Zarząd istniejącemu kontu, gdy w systemie nie ma zarządu")
    restore.add_argument("--email", required=True)
    sub.add_parser("seed-threats", help="Wgraj startowy katalog zagrożeń (ISO 27005)")
    checkpoint_cmd = sub.add_parser("audit-checkpoint",
                                    help="Sprawdź łańcuch audit logu i wypisz checkpoint (JSON) do zapisania poza systemem")
    checkpoint_cmd.add_argument("--timestamp", action="store_true",
                                help="Zapisz też punkt kontrolny ze znacznikiem czasu TSA (jak zadanie w tle)")
    provision = sub.add_parser("keycloak-provision",
                               help="Załóż w Keycloaku konta dla aktywnych użytkowników aplikacji (hasła tymczasowe)")
    provision.add_argument("--dry-run", action="store_true", help="Tylko pokaż, co zostałoby zrobione")
    args = parser.parse_args(argv)

    if args.command == "restore-board-member":
        try:
            with SessionLocal() as db:
                user = restore_board_member(db, args.email)
        except ValueError as exc:
            print(f"Błąd: {exc}", file=sys.stderr)
            return 1
        print(f"Nadano rolę Zarząd: {user.email} (id={user.id})")
        return 0

    if args.command == "audit-checkpoint" and args.timestamp:
        return _timestamped_checkpoint()

    if args.command == "audit-checkpoint":
        with SessionLocal() as db:
            checkpoint = audit_checkpoint(db)
        print(json.dumps(checkpoint, ensure_ascii=False, indent=2))
        # Kod wyjścia 1 przy uszkodzonym łańcuchu – skrypt (np. zadanie cykliczne) wykryje problem bez parsowania.
        return 0 if checkpoint["chain_valid"] else 1

    if args.command == "keycloak-provision":
        return _keycloak_provision(args.dry_run)

    if args.command == "seed-threats":
        with SessionLocal() as db:
            added = seed_threats(db)
        print(f"Dodano zagrożeń: {added} (pominięto istniejące)")
        return 0

    create, _, label = ACCOUNT_COMMANDS[args.command]
    try:
        with SessionLocal() as db:
            user = create(db, args.email, args.name, read_password())
            warning = admin_limit_warning(active_admin_count(db)) if create is create_admin else None
    except ValueError as exc:
        print(f"Błąd: {exc}", file=sys.stderr)
        return 1
    print(f"Utworzono {label} {user.email} (id={user.id})")
    if warning:
        # Konto i tak powstaje: CLI to ścieżka awaryjna, nie wolno jej blokować.
        print(f"Uwaga: {warning}", file=sys.stderr)
    return 0



def _keycloak_provision(dry_run: bool) -> int:
    from app.core.config import settings
    from app.identity.keycloak_admin import KeycloakAdmin, KeycloakAdminError, provision

    if not settings.keycloak_admin_password:
        print("Błąd: ustaw KEYCLOAK_ADMIN_PASSWORD (hasło konta administracyjnego Keycloaka)", file=sys.stderr)
        return 1
    try:
        admin = KeycloakAdmin(settings.keycloak_admin_url, settings.keycloak_admin_user, settings.keycloak_admin_password)
        with SessionLocal() as db:
            results = provision(db, admin, dry_run=dry_run)
    except (KeycloakAdminError, OSError) as exc:
        print(f"Błąd: {exc}", file=sys.stderr)
        return 1
    labels = {"created": "utworzono", "exists": "już jest", "mfa_required": "wymuszono konfigurację TOTP",
              "planned": "do utworzenia"}
    for r in results:
        line = f"{r.email:40} {labels[r.status]}"
        if r.temporary_password:
            line += f"  hasło tymczasowe: {r.temporary_password}"
        print(line)
    if any(r.temporary_password for r in results):
        print()
        print("Przekaż hasła tymczasowe bezpiecznym kanałem; przy pierwszym logowaniu trzeba je zmienić.")
    return 0


def _timestamped_checkpoint() -> int:
    """Punkt kontrolny ze znacznikiem czasu na żądanie. Kod 1: łańcuch uszkodzony, 2: TSA nie potwierdził."""
    from app import models  # noqa: F401  (rejestruje modele – relacje między modułami)
    from app.audit import checkpoints
    from app.audit.models import CheckpointStatus
    try:
        with SessionLocal() as db:
            checkpoint, files = checkpoints.create(db)
    except checkpoints.ChainBroken as exc:
        print(f"Błąd: łańcuch audit logu jest uszkodzony – punkt kontrolny nie powstał ({exc})", file=sys.stderr)
        return 1
    print(json.dumps({
        "checkpoint_id": checkpoint.id, "status": checkpoint.status.value, "last_entry_id": checkpoint.last_entry_id,
        "chain_hash": checkpoint.chain_hash, "entries": checkpoint.entries,
        "gen_time": checkpoint.gen_time.isoformat() if checkpoint.gen_time else None,
        "tsa_name": checkpoint.tsa_name, "error": checkpoint.error,
        "files": [str(f) for f in (files.statement, files.response) if f] if files else None,
    }, ensure_ascii=False, indent=2))
    return 0 if checkpoint.status == CheckpointStatus.TIMESTAMPED else 2


if __name__ == "__main__":
    sys.exit(main())
