# API Plataforma Comercial EMC — imagen de producción (Render, docs/08 §3).
# Python 3.12 + Pango/Cairo (WeasyPrint, documentos PDF) y usuario sin privilegios.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libcairo2 \
    libgdk-pixbuf-2.0-0 \
    shared-mime-info \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/api

# El contexto de construcción es la raíz del repositorio (ver docker-compose.yml
# y render.yaml) para poder horneár el dataset canónico de stands.
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/alembic.ini backend/pyproject.toml ./
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY docs/data/stands-52.json data/stands-52.json
COPY templates/ /srv/templates/

RUN useradd --create-home --uid 10001 apimc
USER apimc

EXPOSE 8000

# Migraciones antes de servir (docs/08 §3).
CMD ["sh", "-c", "python -m alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
