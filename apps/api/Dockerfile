# Build from the repo root: docker build -f apps/api/Dockerfile -t kestrel-api .
FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /uvx /bin/

# Use the image's Python, never a downloaded one.
ENV UV_PYTHON_DOWNLOADS=0 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app

# pyvips (kestrel-core) loads the system libvips at runtime.
RUN apt-get update && apt-get install -y --no-install-recommends libvips42t64 && rm -rf /var/lib/apt/lists/*

# Third-party dependencies: this layer is rebuilt only when manifests or the lockfile change.
COPY pyproject.toml uv.lock .python-version ./
COPY packages/core/pyproject.toml packages/core/
COPY apps/api/pyproject.toml apps/api/
RUN uv sync --frozen --package kestrel-api --no-dev --no-install-workspace

# Workspace source.
COPY packages/core packages/core
COPY apps/api apps/api
RUN uv sync --frozen --package kestrel-api --no-dev

RUN useradd --no-create-home --uid 10001 app
USER app
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
CMD ["uvicorn", "kestrel_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
