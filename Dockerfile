FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml alembic.ini ./
COPY vizflow ./vizflow
COPY alembic ./alembic

# CPU wheels avoid bundling CUDA libraries in the portable default image.
# The optional GPU compose file selects the CUDA wheel index instead.
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir torch --index-url ${TORCH_INDEX_URL} \
    && pip install --no-cache-dir '.[ai,postgres]'

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["sh", "-c", "python -m vizflow.cli.bootstrap && exec uvicorn vizflow.main:app --host 0.0.0.0 --port 8000"]
