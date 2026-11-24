# ---- Base image
FROM python:3.12-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY certs/rds-global-bundle.pem /etc/ssl/rds-global-bundle.pem

# ---- Production dependencies into /app/.venv (lockfile-exact)
FROM base AS deps
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

# ---- Dev: all dependencies, source mounted by compose for reload
FROM base AS dev
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
ENV PATH="/app/.venv/bin:$PATH"
COPY . .
EXPOSE 8080
CMD ["fastapi", "dev", "app/main.py", "--host", "0.0.0.0", "--port", "8080"]

# ---- Migrations: run once per release before the runner swaps (the deploy script does it)
FROM deps AS migrate
ENV PATH="/app/.venv/bin:$PATH"
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./
CMD ["alembic", "upgrade", "head"]

# ---- Production runner
FROM base AS runner
COPY --from=deps /app/.venv /app/.venv
COPY app ./app
ENV PATH="/app/.venv/bin:$PATH" \
    PORT=8080
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1
# Migrations are NOT run here: running them on every container start races across replicas.
# Run them as a one-off step (the `dev` stage has alembic) before rolling out this image.
CMD ["fastapi", "run", "app/main.py", "--port", "8080"]
