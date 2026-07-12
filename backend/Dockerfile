# --- Stage 1: Builder ---
FROM python:3.11-slim-bookworm AS builder

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uv/bin/uv

WORKDIR /app

# Enable bytecode compilation for performance
ENV UV_COMPILE_BYTECODE=1
# Prevent uv from creating a global cache inside the image
ENV UV_CACHE_DIR=/tmp/uv_cache

# Copy only dependency files first for caching
COPY pyproject.toml ./

# Install dependencies into a portable virtualenv (.venv)
# --no-dev ensures we don't include pytest/debug tools in prod
RUN --mount=type=cache,target=/tmp/uv_cache \
    /uv/bin/uv sync --no-dev --no-install-project

# --- Stage 2: Runtime ---
FROM python:3.11-slim-bookworm AS runtime

WORKDIR /app

# Production environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

# Create a non-root user for security
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
RUN groupadd -r appgroup && useradd -r -m -g appgroup appuser

# Copy only the virtualenv from the builder
COPY --from=builder /app/.venv /app/.venv
# Copy the application code
COPY . .

# Set ownership to the non-root user
RUN chown -R appuser:appgroup /app

# Switch to the non-root user
USER appuser

# Expose the API port
EXPOSE 8000

# Health check using the endpoint you already have in main.py
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/ || exit 1

# Start the application with 2 workers (optimized for 0.5 CPU limit in docker-compose)
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--no-access-log"]
