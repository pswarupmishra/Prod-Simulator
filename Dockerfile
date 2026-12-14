FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml alembic.ini ./
COPY vizflow ./vizflow
COPY alembic ./alembic

RUN pip install --no-cache-dir .

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["sh", "-c", "python -m vizflow.cli.bootstrap && exec uvicorn vizflow.main:app --host 0.0.0.0 --port 8000"]
