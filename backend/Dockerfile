# Cele budowania (target): base (wspólny), dev (docker-compose.yml: testy, hot reload), prod (docker-compose.prod.yml).
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /code
# Raporty PDF (WeasyPrint): Pango i HarfBuzz do składu tekstu, fonty DejaVu z polskimi znakami,
# tzdata dla czasu lokalnego w raportach (Europe/Warsaw).
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core tzdata \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8000
# sh zamiast bezpośredniego ./entrypoint.sh – działa nawet bez bitu wykonywalności (montowanie z Windows).
ENTRYPOINT ["sh", "/code/entrypoint.sh"]

# Development: narzędzia testowe, kod montowany z hosta (docker-compose.yml), przeładowanie po zmianie.
FROM base AS dev
COPY requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# Produkcja: tylko zależności uruchomieniowe, kod w obrazie, zwykły użytkownik zamiast roota.
FROM base AS prod
COPY . .
RUN useradd --system --uid 10001 --no-create-home app && chown -R app /code \
    && mkdir -p /var/lib/riskledger/checkpoints && chown app /var/lib/riskledger/checkpoints
# Katalog punktów kontrolnych audit logu należy do użytkownika aplikacji: nowy wolumen przejmie te uprawnienia.
USER app
# Za reverse proxy (Caddy): adres klienta i https z nagłówków X-Forwarded-*. Backend nie jest wystawiony na zewnątrz.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
