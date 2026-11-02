#!/bin/sh
# Najpierw migracje, potem serwer – baza jest zawsze w wersji zgodnej z kodem.
set -e
alembic upgrade head
exec "$@"
