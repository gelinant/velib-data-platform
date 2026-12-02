# Pipeline image: extract + load + dbt in one image.
# Used by the docker compose `extract` and `dbt` services (and as the base
# for the Airflow image variant Dockerfile.airflow is separate, see there).
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Bake the project dependencies (boto3, clickhouse-connect, dbt-clickhouse,
# requests, curl-cffi). uv resolves and writes uv.lock at build time.
COPY pyproject.toml ./
RUN uv sync --no-dev --no-install-project

# Application code.
COPY src/ src/

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app"
