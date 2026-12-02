# Streamlit dashboard image. The app reads ClickHouse (clickhouse-connect),
# not BigQuery: the `app` extra only pulls streamlit + pandas + clickhouse-connect.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml ./
RUN uv sync --no-dev --no-install-project --extra app

COPY src/ src/

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app"

# The data platform runs apps on the host network and sets PORT.
ENV PORT=8080
EXPOSE 8080
CMD streamlit run src/app/main.py --server.port="$PORT" --server.address=0.0.0.0 --server.headless=true
