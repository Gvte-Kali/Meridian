FROM python:3.12.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY engine/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY engine /app/engine
COPY db/migrations /app/db/migrations
COPY config /app/config
USER 10001:10001
CMD ["python", "-m", "engine.api"]
