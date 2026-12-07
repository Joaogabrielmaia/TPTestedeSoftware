FROM python:3.13.18-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv

# Imagem usada para executar os testes automatizados
FROM base AS test
COPY requirements-dev.lock ./
RUN pip install --no-cache-dir -r requirements-dev.lock
COPY pytest.ini ./
COPY app ./app
COPY tests ./tests
COPY scripts ./scripts
CMD ["python", "scripts/generate_evidence.py"]

# Imagem da API (última etapa: é a gerada por um "docker build" simples)
FROM base AS runtime
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY app ./app
RUN useradd --create-home appuser && mkdir data && chown appuser data
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --retries=10 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
