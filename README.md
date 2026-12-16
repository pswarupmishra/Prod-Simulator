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

## Named users and group access

The first startup creates `superadmin` with the bootstrap password `ChangeMe@123!`. You must change it on first sign-in. Set `VIZFLOW_BOOTSTRAP_PASSWORD` (12–128 characters) before first startup to use a different initial password. Changing this environment variable later does not reset an existing account. Use HTTPS and `VIZFLOW_SECURE_COOKIES=true` for hosted deployments. Keep the app on a trusted network until the bootstrap password is changed.

After sign-in, Workbook is the landing page. In **Admin → User Management**, create groups and select their allowed operations, then create named users and assign one or more groups. Select the corresponding view operation when granting create/edit access. Permissions combine across groups and are checked on every API request, in both primary and demo mode. The built-in superadmin has all operations and cannot be deactivated or edited through the user grid. Other users can be deactivated without deleting their records. Passwords are hashed; new/reset passwords require a first-sign-in change. Use the account menu to change your password or sign out. Sessions expire after eight hours; five failed sign-ins lock that account for 15 minutes.

User and group identities live in the primary database, independently of the demo workspace. An optional unique AD identity reference prepares named users for later directory mapping; **AD sign-in and synchronization are not implemented**. Group permissions currently apply to all library contexts; plant-specific access is not yet configurable. The operation catalogue includes forecast execution/results and the simulation prediction UI.

Starter groups are **Viewers**, **KPI Stewards**, **Planners**, and **Access Administrators**. Customize them or create additional groups. Only superadmin can delegate access-administration permissions. Shared context dropdown metadata is available to signed-in users so authorized workflows can load their selectors. Menu permissions refresh on window focus and every minute; API enforcement is immediate.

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

Open http://localhost:5173 and sign in. Browser-supplied identity and role headers are no longer trusted; API callers need an authenticated session cookie.

## Configuration

Copy `.env.example` to `.env`. The default database is `./data/vizflow.db`; both API and worker resolve it from the repository root. Run `alembic upgrade head` before either process.

Providers:

- `deterministic`: default, dependency-light test provider. It deliberately responds to plan changes.
- `timesfm3_mlx`: opt-in local TimesFM 3 adapter for Apple Silicon. The downloaded TimesFM 3 weights are restricted to non-commercial, non-production use. No fallback occurs if it is unavailable.

Real-model smoke result on the current Apple Silicon host: TimesFM 3.0.2, checkpoint revision `297aa8f81ab7e152fa70c00de64e2da596d50572`, MLX/Metal, `Y=(3,365)`, `C=(2,367)`, horizon 2, point output `(3,2)`, quantiles `(3,2,9)`, 9.85 seconds including model load. Outputs were finite and quantiles ordered. This validates integration, not forecast accuracy.

## Prophet EDA

In a saved dataset's EDA, select a KPI and click **Analyze trend & seasonality**.
Prophet fits historical trend and additive seasonal effects locally; it does not run a simulation or replace TimesFM.
Eligibility uses actual median timestamp spacing, not the interval label. Daily, weekly,
30.44-day monthly and yearly cycles require at least four observations per cycle and
two cycles of history (three for monthly). Daily records cannot identify within-day effects;
monthly records can identify yearly effects with sufficient history. Eight numeric observations
are required; missing values are omitted and analysis is limited to 10,000 observations.
Seasonal strength is descriptive, not a significance test. Charts evaluate observed timestamps
only, with no interpolation of missing periods. Results are cached in memory, keyed by values.
Prophet is included in the standard Python/Docker dependencies.

## Simulation run prediction (TimesFM 3)

Open **Simulation List → Simulation runs → Data → Run prediction**. The API reads the
saved scenario dataset and run, supplies all historical Y targets together with historical
and future X predictors to TimesFM 3, and persists the output against the run UUID.
The grid displays **Min (P10), Median (P50), Max (P90)**; the outer values are uncertainty
estimates, not guaranteed extrema. Historical actuals and saved X inputs are never replaced.
The **Data** tab shows historical actuals and saved inputs. The separate **Predictions** tab
lists saved results by unique `PRED-…` ID, creation time and creator. Select an earlier run
to inspect it. **Rerun prediction** uses all original historical data and saved future X inputs
and saves a new prediction without overwriting earlier runs. Previous forecasts are not
fed back as historical actuals. Retrying the same `Idempotency-Key` returns the same result;
a fresh action/key creates another prediction run.
The graph icon beside a selected prediction switches between its grid and a line chart.
Choose one Y KPI (or planned X predictor) at a time. Values are min–max normalized to
0–1 over the full historical/future range, including forecast bounds; constant series
appear at 0.5. Tooltips retain original grid values and units. A shaded forecast period,
dashed median and P10–P90 band distinguish predictions from actuals. The bottom slider
zooms without changing the normalization scale.
Execution requires the `forecast.run` operation and a non-archived simulation.

This integration uses the local Apple Silicon MLX backend (`pip install '.[timesfm-mlx]'`)
and a pre-downloaded TimesFM 3 checkpoint. Set `TIMESFM_CHECKPOINT` to the local checkpoint
directory; the pinned revision in the local Hugging Face cache is also recognized offline.
No cloud data upload, automatic weight download, synthetic fallback, or silent imputation occurs.
The standard Linux Docker image does not include the MLX backend and will return a setup
error for prediction; a separate compatible model API/backend is needed there.
The TimesFM 3 weights are for **non-commercial, non-production use only**.
Run `python -m alembic upgrade head` before starting an existing installation.

API: `GET` / `POST /api/v1/simulations/{simulation_id}/input-runs/{run_id}/predictions`;
`GET .../predictions/{prediction_id}` retrieves a selected result. The singular `/prediction`
endpoint remains compatible (GET returns the latest result).
Requests use the active primary/demo database. Inference is serialized within each API process.
Missing values, timestamp gaps, incompatible cadence, and unsupported tensor sizes are rejected.

## Management report PDF

In a selected saved prediction, click **Report** beside Graph/Data to download a printable,
JSW-branded A4 management report. It includes simulation/group/scenario and mapping details,
historical and planned dataset descriptions, execution author/time and identifiers, then
Y charts followed by X charts stacked vertically. Fixed-rule management notes compare the
forecast median with the trailing historical baseline, show uncertainty and flag configured
KPI-limit exceptions. These are descriptive observations, not causal or accuracy claims.
Reports use saved data only: downloading does not rerun the model or change records.
The same saved content produces a byte-identical PDF; narrative is not LLM-generated.

## Test commands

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
