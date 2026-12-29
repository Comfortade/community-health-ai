FROM python:3.11-slim AS base

WORKDIR /app
RUN python -m pip install --no-cache-dir uv==0.14.0
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend ./backend
COPY alembic ./alembic
COPY scripts ./scripts
COPY alembic.ini ./
ENV PYTHONPATH=/app/backend
ENV UPLOAD_STORAGE_DIR=/app/data/uploads

FROM base AS core
CMD ["/app/.venv/bin/uvicorn", "app.main:app", "--app-dir", "/app/backend", "--host", "0.0.0.0", "--port", "8765"]

FROM base AS transformers
RUN uv sync --locked --no-dev --extra inference-transformers
CMD ["/app/.venv/bin/uvicorn", "app.main:app", "--app-dir", "/app/backend", "--host", "0.0.0.0", "--port", "8765"]
