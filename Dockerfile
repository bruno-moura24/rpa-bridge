FROM python:3.12-slim AS base
WORKDIR /projeto
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PLAYWRIGHT_BROWSERS_PATH=/navegadores
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home app && mkdir capturas && chown app capturas

# API e biblioteca: não precisam de navegador.
FROM base AS web
COPY . .
USER app

FROM base AS robo
# libatomic1: usada pelo Playwright e ausente na imagem slim.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*
COPY . .
USER app
CMD ["python", "-m", "app.worker"]

FROM robo AS testes
USER root
RUN pip install --no-cache-dir -r requirements-dev.txt
USER app
CMD ["python", "-m", "pytest", "-p", "no:cacheprovider"]
