FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

COPY pyproject.toml .
COPY app ./app
COPY alembic.ini .
COPY migrations ./migrations

RUN pip install --upgrade pip && pip install ".[monitoring]"

# Run as an unprivileged user.
RUN useradd --system --no-create-home appuser
USER appuser

# Render provides $PORT.
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
