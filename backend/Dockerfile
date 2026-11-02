FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /code
# Domyślnie obraz deweloperski (z pytest). Produkcyjny: --build-arg REQUIREMENTS=requirements.txt
ARG REQUIREMENTS=requirements-dev.txt
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r ${REQUIREMENTS}
COPY . .
EXPOSE 8000
# sh zamiast bezpośredniego ./entrypoint.sh – działa nawet bez bitu wykonywalności (montowanie z Windows).
ENTRYPOINT ["sh", "/code/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
