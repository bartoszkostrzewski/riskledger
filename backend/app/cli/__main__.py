"""Narzędzia administracyjne uruchamiane z wiersza poleceń.

    docker compose exec backend python -m app.cli create-admin --email admin@firma.pl --name "Anna Nowak"
    docker compose exec backend python -m app.cli seed-threats

Hasło jest pobierane interaktywnie (nie trafia do historii poleceń) albo ze zmiennej
RISKLEDGER_ADMIN_PASSWORD, gdy potrzebny jest tryb nieinteraktywny (np. skrypt).
"""
import argparse
import sys

from app.cli.commands import create_admin, read_password, seed_threats
from app.core.database import SessionLocal


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("create-admin", help="Utwórz konto administratora")
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True, help="Imię i nazwisko")
    sub.add_parser("seed-threats", help="Wgraj startowy katalog zagrożeń (ISO 27005)")
    args = parser.parse_args(argv)

    if args.command == "seed-threats":
        with SessionLocal() as db:
            added = seed_threats(db)
        print(f"Dodano zagrożeń: {added} (pominięto istniejące)")
        return 0

    try:
        with SessionLocal() as db:
            user = create_admin(db, args.email, args.name, read_password())
    except ValueError as exc:
        print(f"Błąd: {exc}", file=sys.stderr)
        return 1
    print(f"Utworzono administratora {user.email} (id={user.id})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
