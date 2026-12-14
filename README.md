# VizFlow OpsSim

GenAI Operational Simulator: configure KPIs, build versioned mappings and scenarios, create historical datasets, explore EDA, and prepare simulation groups and named simulation runs with predictor inputs.

The interface uses JSW Steel branding with a readable, blue-led SaaS theme. Open **Documentation → User Guide** for the illustrated business-user setup walkthrough. Developed by VJNR MoM Team.

## Run in one command (Docker)

Install Docker Desktop (or Docker Engine with Compose v2), clone this repository, and run from its root:

```bash
docker compose up --build -d
```

Open [VizFlow OpsSim](http://localhost:8080/#workbook). No local Python or Node installation is needed.

The Docker web image includes the current UI, bundled JSW logo, and user-guide screenshots; no external font service is required.

The command builds the UI and API, applies database migrations, initializes starter KPI data on an empty primary database, initializes a separate demo database on first startup, and starts the background worker. Switch between primary and demo in **Admin settings**; use **Demo setup** to recreate demo data. Create scenario datasets through Data Creation.

Both SQLite databases persist in the `vizflow-data` Docker volume. Existing local `data/*.db` files are not copied into the image or uploaded to GitHub. Existing container data is preserved when restarting or rebuilding.

```bash
docker compose logs -f       # view logs
docker compose down          # stop; keep database volume
docker compose up --build -d  # rebuild and start after pulling updates
```

If port 8080 is occupied: `WEB_PORT=8081 docker compose up --build -d` and open http://localhost:8081. Avoid `docker compose down -v` unless you intend to permanently remove the container databases.

The Docker setup uses the deterministic forecasting provider. The optional Apple Silicon MLX provider is a local-host feature and is not included in the Linux container. Saved simulation run inputs are preparation data; future Y values remain pending until predictions are available.

## Quick start

Prerequisites: Python 3.11+, Node 20+, npm.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
python -m vizflow.cli.bootstrap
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
