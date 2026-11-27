# Build from the repo root: docker build -f apps/worker/Dockerfile -t kestrel-worker .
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
COPY apps/worker/pyproject.toml apps/worker/
RUN uv sync --frozen --package kestrel-worker --no-dev --no-install-workspace

# Workspace source.
COPY packages/core packages/core
COPY apps/worker apps/worker
RUN uv sync --frozen --package kestrel-worker --no-dev

RUN useradd --no-create-home --uid 10001 app
USER app
ENV PATH="/app/.venv/bin:$PATH"
CMD ["kestrel-worker"]
