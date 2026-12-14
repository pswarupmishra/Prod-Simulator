# VizFlow KPI Simulation Workbench

Local-first planning and conditional forecasting for daily plant KPIs. A planner selects exactly three targets, supplies a complete future plan for every remaining KPI, and receives three aligned forecasts.

## Quick start

Prerequisites: Python 3.11+, Node 20+, npm.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
python -m alembic upgrade head
python -m vizflow.cli.seed --days 365
uvicorn vizflow.main:app --reload
```

In another terminal:

```bash
source .venv/bin/activate
python -m vizflow.worker
```

And for the UI:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Demo requests use headers `X-User-Id: demo-planner`, `X-Role: planner`, and `X-Units: HSM-2`.

## Docker

Start the API, background worker, and web UI with:

```bash
docker compose up --build
```

Open http://localhost:8080. The primary and demo SQLite databases are persisted in the `vizflow-data` volume. The demo database remains separate from the primary database, including after a future primary-database migration to PostgreSQL.

## Configuration

Copy `.env.example` to `.env`. The default database is `./data/vizflow.db`; both API and worker resolve it from the repository root. Run `alembic upgrade head` before either process.

Providers:

- `deterministic`: default, dependency-light test provider. It deliberately responds to plan changes.
- `timesfm3_mlx`: opt-in local TimesFM 3 adapter for Apple Silicon. The downloaded TimesFM 3 weights are restricted to non-commercial, non-production use. No fallback occurs if it is unavailable.

Real-model smoke result on the current Apple Silicon host: TimesFM 3.0.2, checkpoint revision `297aa8f81ab7e152fa70c00de64e2da596d50572`, MLX/Metal, `Y=(3,365)`, `C=(2,367)`, horizon 2, point output `(3,2)`, quantiles `(3,2,9)`, 9.85 seconds including model load. Outputs were finite and quantiles ordered. This validates integration, not forecast accuracy.

## Checks

```bash
python -m pytest
cd frontend && npm test && npm run build
```

The PostgreSQL transfer command supports `dry-run`, `copy`, and `verify` modes after installing `.[postgres]`:

```bash
SOURCE_DATABASE_URL=sqlite:///./data/vizflow.db \
DESTINATION_DATABASE_URL=postgresql+psycopg://host/db \
vizflow-transfer dry-run
```

Plant observations are imported through a read-only boundary. Scenarios and forecasts are stored only in VizFlow; the application never writes to MES or APS.
