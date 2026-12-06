# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv/identity-guard

# curl is needed for the container healthcheck
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first (layer caching)
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# spaCy NLP model required by Microsoft Presidio's default AnalyzerEngine
RUN python -m spacy download en_core_web_lg

# Application code
COPY app ./app

# Run as a non-root user
RUN useradd --create-home --uid 10001 iguard \
    && chown -R iguard:iguard /srv/identity-guard
USER iguard

EXPOSE 8000

# workers=1: the spaCy NLP model lives in-process; scale by running more replicas
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers"]
