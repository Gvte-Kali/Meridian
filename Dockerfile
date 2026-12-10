FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY engine/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY engine /app/engine
COPY db/migrations /app/db/migrations
COPY config /app/config
RUN chmod -R a+rX /app
USER 10001:10001
CMD ["python", "-m", "engine.api"]
