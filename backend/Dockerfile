FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY backend/requirements.txt /tmp/backend.txt
COPY agents/requirements.txt /tmp/agents.txt
COPY rag/requirements.txt /tmp/rag.txt
COPY mcp-server/requirements.txt /tmp/mcp.txt

RUN sed -i '/^pywin32==/d' /tmp/mcp.txt && \
    pip install --no-cache-dir \
      -r /tmp/backend.txt \
      -r /tmp/agents.txt \
      -r /tmp/rag.txt \
      -r /tmp/mcp.txt && \
    pip check

RUN groupadd --gid 10001 sre && \
    useradd --uid 10001 --gid 10001 --create-home sre

COPY --chown=10001:10001 backend/ backend/
COPY --chown=10001:10001 agents/ agents/
COPY --chown=10001:10001 rag/ rag/
COPY --chown=10001:10001 mcp-server/ mcp-server/
COPY --chown=10001:10001 knowledge-base/ knowledge-base/
COPY --chown=10001:10001 alembic.ini .

RUN mkdir -p /app/.local && \
    chown 10001:10001 /app/.local

USER 10001:10001

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
