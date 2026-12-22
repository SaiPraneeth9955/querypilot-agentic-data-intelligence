FROM node:24-bookworm-slim AS web
WORKDIR /build
COPY package*.json ./
RUN npm ci
COPY index.html tsconfig.json vite.config.ts ./
COPY public ./public
COPY src ./src
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.12.10 AS uv
FROM python:3.12-slim AS app
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY querypilot ./querypilot
COPY benchmarks ./benchmarks
COPY docs/evidence ./docs/evidence
COPY --from=web /build/dist ./dist
RUN useradd --system --create-home pilot && mkdir /app/data && chown pilot /app/data
ENV QP_DATA=/app/data QP_OLLAMA_URL=http://host.docker.internal:11434 QP_SERVE_WEB=1
USER pilot
EXPOSE 8000
HEALTHCHECK CMD ["/app/.venv/bin/python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/api/health', timeout=2).close()"]
CMD ["/app/.venv/bin/python", "-m", "uvicorn", "querypilot.app:app", "--host", "0.0.0.0", "--port", "8000"]
