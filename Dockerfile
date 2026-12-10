FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

FROM runtime AS web
RUN --mount=type=bind,source=web,target=/source \
    pip install --no-cache-dir -r /source/requirements.txt && \
    cp -R /source /app/web && chmod -R a+rX /app/web
USER 10002:10002
CMD ["uvicorn", "web.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]

FROM runtime AS engine
RUN --mount=type=bind,source=engine,target=/source/engine \
    --mount=type=bind,source=db/migrations,target=/source/migrations \
    --mount=type=bind,source=config,target=/source/config \
    pip install --no-cache-dir -r /source/engine/requirements.txt && \
    mkdir -p /app/db && cp -R /source/engine /source/config /app/ && \
    cp -R /source/migrations /app/db/ && chmod -R a+rX /app
USER 10001:10001
CMD ["python", "-m", "engine.api"]
