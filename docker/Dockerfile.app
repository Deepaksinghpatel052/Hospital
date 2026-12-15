# Image = Python runtime + packages only. The code is NOT copied in:
# docker-compose mounts the project folder at /app, so a code change needs only a restart.
# Rebuild (docker compose up -d --build) only when requirements-server.txt changes.
ARG PYTHON_VERSION=3.14
FROM python:${PYTHON_VERSION}-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt requirements-server.txt /tmp/req/
RUN pip install --no-cache-dir --timeout 120 --retries 10 -r /tmp/req/requirements-server.txt \
    && rm -rf /tmp/req

EXPOSE 8000
CMD ["sh", "-c", "sed 's/\\r$//' /app/docker/app-start.sh | sh"]
