FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN useradd --create-home --uid 10001 diabcare
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app ./app
COPY db ./db
COPY scripts ./scripts
# dossier des justificatifs (monté en volume en production) appartenant à l utilisateur non-root
RUN mkdir -p /app/uploads && chown diabcare:diabcare /app/uploads
USER diabcare
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
# Migrations puis API (2 workers ; le planificateur ne tourne que dans le conteneur « worker »)
CMD ["sh", "-c", "python -m app.db.migrate && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2 --proxy-headers"]
