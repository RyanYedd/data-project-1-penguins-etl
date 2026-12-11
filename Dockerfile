FROM python:3.13-slim

LABEL org.opencontainers.image.title="penguins-etl" \
      org.opencontainers.image.description="DS2022 Data Project 1: containerized Palmer Penguins ETL pipeline" \
      org.opencontainers.image.source="https://github.com/ryanyedd/data-project-1-penguins-etl" \
      org.opencontainers.image.licenses="MIT"

COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /bin/uv

RUN useradd --create-home app

WORKDIR /app

# Install locked dependencies first so this layer is cached between code changes.
# The dev group (pytest) is included so the tests can run inside the image.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-cache

COPY src/ ./src/
COPY tests/ ./tests/
COPY data/ ./data/

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH="/app/src" \
    PYTHONDONTWRITEBYTECODE=1

RUN mkdir -p /app/output && chown app:app /app/output
USER app

# Default: run the full pipeline on the bundled sample, writing to /app/output
# (mount a host folder there so the results persist after the container exits).
ENTRYPOINT ["python", "-m", "penguins_etl.pipeline"]
CMD ["--input", "data/penguins.csv", "--output-dir", "output"]
