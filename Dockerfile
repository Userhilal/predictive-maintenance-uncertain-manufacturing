# Maintenance Lab with its agent and local text recognition. It holds no model, no data and no secret.
FROM python:3.11.9-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir uv==0.9.18

ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY agent_env agent_env
COPY rag_env rag_env
RUN uv sync --locked --no-dev --no-cache --project agent_env --python /usr/local/bin/python3.11 \
 && uv venv --python /usr/local/bin/python3.11 rag_env/.venv \
 && uv pip install --no-cache --python rag_env/.venv/bin/python -r rag_env/requirements.txt

COPY . .
RUN useradd --uid 10001 --create-home app && mkdir state && chown app state
USER app
VOLUME /app/state

ENTRYPOINT ["agent_env/.venv/bin/python", "-m", "dashboard.server", "--container", "--database", "/app/state/maintenance.sqlite3"]
CMD ["--port", "8765"]
