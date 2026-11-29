FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /code
# Raporty PDF (WeasyPrint): Pango i HarfBuzz do składu tekstu, fonty DejaVu z polskimi znakami,
# tzdata dla czasu lokalnego w raportach (Europe/Warsaw).
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core tzdata \
    && rm -rf /var/lib/apt/lists/*
# Domyślnie obraz deweloperski (z pytest). Produkcyjny: --build-arg REQUIREMENTS=requirements.txt
ARG REQUIREMENTS=requirements-dev.txt
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r ${REQUIREMENTS}
COPY . .
EXPOSE 8000
# sh zamiast bezpośredniego ./entrypoint.sh – działa nawet bez bitu wykonywalności (montowanie z Windows).
ENTRYPOINT ["sh", "/code/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
