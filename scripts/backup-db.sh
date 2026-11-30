#!/bin/sh
# Kopia zapasowa baz (aplikacja i Keycloak) na serwerze Linux. Użycie z katalogu głównego repo:
#   scripts/backup-db.sh [plik-compose]        (domyślnie docker-compose.prod.yml)
# Do crona np.: 0 2 * * * cd /srv/riskledger && scripts/backup-db.sh >> backups/backup.log 2>&1
set -eu
COMPOSE_FILE="${1:-docker-compose.prod.yml}"
OUT_DIR="${OUT_DIR:-backups}"
STAMP=$(date +%Y%m%d-%H%M%S)
dc() { docker compose -f "$COMPOSE_FILE" "$@"; }

mkdir -p "$OUT_DIR"
umask 077   # zrzut zawiera wszystkie dane – czytelny tylko dla właściciela
DB_USER=$(dc exec -T db printenv POSTGRES_USER)
APP_DB=$(dc exec -T db printenv POSTGRES_DB)
DATABASES="$APP_DB"
if [ "$(dc exec -T db psql -U "$DB_USER" -d "$APP_DB" -tAc "SELECT 1 FROM pg_database WHERE datname = 'keycloak'")" = "1" ]; then
  DATABASES="$DATABASES keycloak"
fi
for NAME in $DATABASES; do
  dc exec -T db pg_dump -U "$DB_USER" -d "$NAME" -Fc > "$OUT_DIR/$NAME-$STAMP.dump"
  echo "OK: $OUT_DIR/$NAME-$STAMP.dump"
done
