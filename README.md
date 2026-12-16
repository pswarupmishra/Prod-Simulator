# VizFlow OpsSim

GenAI Operational Simulator: configure KPIs, build versioned mappings and scenarios, create historical datasets, explore EDA, and prepare simulation groups and named simulation runs with predictor inputs.

The interface uses JSW Steel branding with a readable, blue-led SaaS theme. Open **Documentation → User Guide** for the illustrated business-user setup walkthrough. Developed by VJNR MoM Team.

Open **Documentation → Solution Overview** for the ten-page CIO/COO executive
briefing and printable PDF, placed before User Guide. It includes an illustrative
30-day HSM planning example, distribution/time-series/Monte Carlo input choices,
validation and deployment considerations. The reproducible PDF source is
`docs/build_solution_overview.py`; run it with the project Python environment to
regenerate the packaged `frontend/public/documents/` artifact. The existing
`guide.view` documentation permission covers both pages.

## Public steel-energy example

Open **Documentation → A practical guide** for the illustrated 18-chapter PDF and in-app reader. It covers source preparation, the six KPIs, scenario and dataset creation, simulation setup, input methods, real captured monthly prediction results and a historical validation test. The guide reports material forecast errors and distinguishes observational sensitivity from causal savings. Rebuild with `python docs/build_practical_guide.py`; the retained result snapshot and original screenshots are in `frontend/public/documents/practical-guide/`. Refresh actual example predictions only when intended with `python docs/capture_practical_results.py` after loading the public pack.

For the complete five-scenario catalogue, open **Admin settings → Demo setup → Load public-data examples**. This separate additive action works offline with an attributed bundled UCI source ZIP, including in Docker. It populates 30 scoped KPI definitions, configuration options, five mappings/scenarios/groups, 15 historical datasets, 25 simulations and 100 input runs. It never resets the Demo database or writes to the primary database, and repeated loads do not duplicate the pack. Existing simulation-variable limits must permit at least three X and three Y variables; the loader does not raise configured limits automatically. Generate prediction results from each input run's Data panel.

The five planning contexts under Production / PUBLIC-UCI / DAEWOO-Reference are Demand Planning, Reactive Energy, Load Scheduling, Power Quality and Operating Stability. They reuse the same observed public facility with distinct questions and mappings, rather than representing five different plants. Each context has full-year, 183-day and 90-day history, and five simulations spanning 7, 14, 30, 45 and 60-day horizons. Input sensitivities use percentage-point changes for percentage measures and relative percentage changes for energy measures. Source attribution is bundled in `vizflow/assets/steel-energy-uci.txt`.

Download the ZIP from [UCI Steel Industry Energy Consumption](https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption), then run:

```bash
python -m vizflow.cli.public_energy_example --archive /path/to/download.zip --predict
```

This additive, repeatable importer targets **Demo SQLite only**, without resetting existing records. Select Production / PUBLIC-UCI / Steel Energy / DAEWOO-Reference. The example contains six KPIs, 365 daily historical rows, one scenario, one 30-day simulation, and four named runs with saved predictions: baseline demand, power-factor sensitivity, load-mix sensitivity and electrical stress.

Source: Sathishkumar V E, Shin and Cho (2021), DOI 10.24432/C52G8C, CC BY 4.0. All 35,040 quarter-hour records are checked for 96 distinct times per labelled day. The source places midnight at the end of its labelled day; aggregation preserves those labels. Electricity and reactive energy are summed; power factors are arithmetic daily means, not engineering aggregate power factors; maximum-load share is the percentage of intervals labelled Maximum_Load. CO2 is excluded because source units are ambiguous and it may duplicate the energy signal.

The January 2019 input assumptions repeat the trailing four-week weekday means with explicit adjustments (percentage points, capped at 0–100). They are hypothetical, not measured future values. Use historical Validation to evaluate prediction error. Sensitivity results are observational model responses, not causal estimates or guaranteed energy/cost savings. The imported description retains source attribution and the raw CSV SHA-256.

## Run in one command (Docker)

Start with the [business-user WSL/RHEL setup and recovery guide](docs/SETUP-AND-RECOVERY.md)
for first installation, all public demo packs, safe shutdown, backups and fresh-demo recovery.

Windows users: see the [step-by-step WSL2 guide](docs/WSL.md), including first login,
AI checkpoint setup, persistence, updates and troubleshooting. For Docker-specific
environment defaults use `.env.docker.example`, not a native-machine checkpoint path.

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

Simulation prediction now selects a backend for the operating system: native Apple Silicon uses MLX when installed; Linux x86/ARM, WSL2, Windows and Intel Macs use PyTorch. Docker runs Linux and therefore uses PyTorch even on an Apple Silicon host. The default image includes CPU inference. The first prediction downloads the pinned checkpoint (several GB) if downloads are enabled; it is retained in the separate `vizflow-model-cache` volume. No business observations are uploaded. CPU forecasts can take considerably longer than GPU forecasts. The legacy deterministic test provider remains available separately.

## Named users and group access

### Populate future X predictor columns

In **Add simulation run**, click an X KPI column header. Alongside statistical
distributions, two mutually exclusive checkbox modes are available:

- **Populate from Time Series Prediction** forecasts that KPI independently from
  its timestamped history, fills the configured horizon with median forecasts,
  and shows an indeterminate progress indicator (the model does not report a
  completion percentage).
- **MC Simulation** uses empirical bootstrap sampling from historical observations.
  Set 100–100,000 paths (at most 5 million generated points); a completed-path
  counter and progress bar show actual progress. One randomly selected path fills
  the column. Independent bootstrap sampling preserves the marginal historical
  distribution, not trend, seasonality or cross-KPI dependence.

Both modes replace only the selected column and leave values editable. Statistical
distribution min/max controls do not clip either mode. Save the simulation run to
persist generated values. The AI mode rejects stale grid dates/configuration and
uses the configured OS/architecture-specific backend.

The first startup creates `superadmin` with the bootstrap password `ChangeMe@123!`. You must change it on first sign-in. Set `VIZFLOW_BOOTSTRAP_PASSWORD` (12–128 characters) before first startup to use a different initial password. Changing this environment variable later does not reset an existing account. Use HTTPS and `VIZFLOW_SECURE_COOKIES=true` for hosted deployments. Keep the app on a trusted network until the bootstrap password is changed.

After sign-in, Workbook is the landing page. In **Admin → User Management**, create groups and select their allowed operations, then create named users and assign one or more groups. Select the corresponding view operation when granting create/edit access. Permissions combine across groups and are checked on every API request, in both primary and demo mode. The built-in superadmin has all operations and cannot be deactivated or edited through the user grid. Other users can be deactivated without deleting their records. Passwords are hashed; new/reset passwords require a first-sign-in change. Use the account menu to change your password or sign out. Sessions expire after eight hours; five failed sign-ins lock that account for 15 minutes.

User and group identities live in the primary database, independently of the demo workspace. An optional unique AD identity reference prepares named users for later directory mapping; **AD sign-in and synchronization are not implemented**. The operation catalogue includes forecast execution/results and the simulation prediction UI.

In **Admin → User Management → Add/Edit user → Library context access**, assign one or
more configured sites, processes or plants. A site with blank process/plant covers all its
children; a site/process with blank plant covers all plants in that process. An exact triple
grants only that plant context. Active named users require at least one assignment.
Existing users without assignments retain Workbook access but see no context-specific data
until an administrator assigns contexts. Context grants combine with group operations:
both are required. Superadmin is unrestricted. Assignments use business dimension values
and apply to matching contexts in both primary and demo workspaces.

Workspaces are configured under **Project configuration → Workspace configuration**.
Production, Quality, Planning and Maintenance are supplied initially; administrators can
add more labels. Existing libraries are migrated to Production without changing IDs or
business records. Existing named users with context assignments retain Production access.
In User Management, select one or more workspaces for each active user in addition to their
site/process/plant assignments. New users receive no implicit workspace grants.

The library-context filter includes Workspace. The active workspace appears below the account
icon in the page header; it can also be changed from the account menu on any page. Switching
workspace clears open editors and reloads context-specific lists. Workspace assignments apply
in both primary and demo databases. Superadmin may select any configured workspace.
API callers select the active workspace with `X-Workspace`; requests are still checked against
the user's assignments, so changing the header never grants access. With no header, named
users default to their first assigned workspace and superadmin defaults to Production.
Libraries are unique by Workspace + Site + Process + Plant within a project, and independent
libraries may reuse business KPI codes. Removing an assigned or used workspace is blocked.

Context dropdowns cascade through permitted combinations after sign-in. API queries and
writes enforce the same boundaries, including indirect dataset, simulation, run, prediction
and report IDs. Legacy unit-only records cannot be attributed to a context and are restricted
to superadmin. Shared project-wide configuration continues to use its existing group operations.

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
- `vizflow_ai` / `timesfm3_auto`: automatic native model backend selection. Existing `timesfm3_mlx` saved provider names are routed through the same auto selector for portability. The downloaded TimesFM 3 weights remain restricted to non-commercial, non-production use. Backend selection never substitutes synthetic forecasts.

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

The gear beside Run/Rerun prediction opens **Model Parameters**. Controls include history
window (2–15,360 periods), per-KPI normalization, symmetric averaging, conditional
non-negative outputs and predictor-edge padding. Each has a business explanation and steel
example. **Defaults** resets the draft; **Apply to next prediction** applies it without
changing saved results. Every prediction stores a complete parameter snapshot in its manifest;
select a saved result and open the gear to inspect its recorded settings. Older predictions
are explicitly marked as having no recorded settings. P10/P50/P90 and horizon remain fixed
by the output format and saved simulation run respectively.
The graph icon beside a selected prediction switches between its grid and a line chart.
Choose one Y KPI (or planned X predictor) at a time. Values are min–max normalized to
0–1 over the full historical/future range, including forecast bounds; constant series
appear at 0.5. Tooltips retain original grid values and units. A shaded forecast period,
dashed median and P10–P90 band distinguish predictions from actuals. The bottom slider
zooms without changing the normalization scale.
Execution requires the `forecast.run` operation and a non-archived simulation.

Install the architecture-appropriate dependencies on a native host:

```bash
pip install -e '.[ai]'
python -m vizflow.cli.prepare_model --download
```

The prepare command downloads the pinned checkpoint only; no business data is sent.
Set `VIZFLOW_MODEL_CHECKPOINT` to a checkpoint directory on the current machine if
using existing local weights. The legacy `TIMESFM_CHECKPOINT` variable remains supported;
remove any old Mac-specific path when moving to Linux/WSL. With no path, the shared
Hugging Face cache is used. Native installs default to offline operation after preparation.
`VIZFLOW_MODEL_ALLOW_DOWNLOAD=true` permits downloads on first inference. Docker enables
this by default unless overridden in .env. For offline Docker setup, prepare/cache weights
once with `docker compose run --rm api python -m vizflow.cli.prepare_model --download`.

`VIZFLOW_AI_BACKEND=auto` selects MLX on supported Apple Silicon with MLX installed,
otherwise PyTorch. `VIZFLOW_AI_DEVICE=auto` selects CUDA when exposed and supported by
the installed PyTorch build, otherwise CPU. Override with `cpu` or `cuda`; an explicitly
requested but unavailable CUDA device fails clearly instead of silently changing devices.
No automatic synthetic fallback or missing-value imputation occurs.

Default Docker CPU deployment (Linux x86/ARM or WSL2 with Docker):

```bash
docker compose up --build -d
```

Optional NVIDIA CUDA deployment, requiring compatible NVIDIA drivers and container runtime:

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build -d
```

The GPU override builds CUDA-enabled wheels and exposes GPUs to API/worker containers.
WSL2 needs GPU-capable Windows drivers and Docker GPU support; without them use the
standard CPU deployment. Allow sufficient disk space for images/checkpoint and several GB
of RAM beyond model weights. Increase resources or reduce the model history window if
memory is constrained. Proxy timeout is 30 minutes for model download/loading and CPU runs.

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
# Public reference simulations

## Additional cross-industry public demos

In **Admin settings → Demo setup**, choose **Load cross-industry demos** for four
additional distinct UCI sources (five including the existing steel-energy pack).
This additive, idempotent, Demo-only loader creates 4 scenarios, 24 KPIs, 4 mappings,
12 historical datasets, 4 groups, 20 simulations and 80 hypothetical input runs.
Use Production / PUBLIC-UCI and choose the corresponding process/reference plant.

| Reference source | Process | Retained daily history | X → Y |
| --- | --- | --- | --- |
| [Bike Sharing](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset), Fanaee-T (2013), DOI 10.24432/C5W894 | Mobility demand planning | 2012-01-02–2012-12-31, 365 days | Temperature index, humidity, wind → casual, registered, total rentals |
| [Appliances Energy](https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction), Candanedo (2017), DOI 10.24432/C5VC8G | Building energy planning | 2016-01-12–2016-05-26, 136 days | Outdoor temperature, humidity, wind → appliance kWh, lighting kWh, kitchen temperature |
| [Beijing Air Quality](https://archive.ics.uci.edu/dataset/501/beijing+multi+site+air+quality+data), Chen (2017), DOI 10.24432/C5RK5G | Air quality outlook | 2013-03-01–2013-08-27, 180 days | Temperature, pressure, wind → PM2.5, PM10, NO2 |
| [Metro Traffic](https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume), Hogue (2019), DOI 10.24432/C5X60B | Transport capacity planning | 2017-10-01–2018-09-30, 365 days | Temperature, rain, cloud → mean hourly traffic, peak, variability |

All four sources are CC BY 4.0, public reference data, not JSW plant measurements.
The compact offline extract and attribution ship in `vizflow/assets/public-operations.zip`,
including the raw CSV SHA256 and exact aggregation method for each source.
Reproduce by downloading the official UCI archives to `/private/tmp/bike.zip`,
`appliances.zip`, `beijing.zip`, `traffic.zip`, then running
`.venv/bin/python docs/build_public_operations.py`. No extra Docker dependency/download.
Only consecutive retained windows are used, without imputation. Building energy
requires 144 readings/day; Beijing and traffic require at least 18 valid hours
(partial coverage can bias daily means). Traffic duplicate weather-label hours
use the first source row; implausible temperature/rain records are excluded.
Bike temperature stays a source index, not Celsius; rental totals are dependent
on the two rental components. Each demo includes baseline/driver sensitivities,
not causal experiments. Predictions are generated on demand, never fabricated.

# Remote PostgreSQL configuration

Superadmin can configure **Admin settings → Remote PostgreSQL connection** with
the external server hostname/IP, port, database, username, password and TLS mode.
No PostgreSQL container is provisioned: the server must be reachable from API and
worker containers and the database/user must already exist. TLS defaults to
`require`; certificate-verifying modes need appropriate PostgreSQL client CA
certificates installed/mounted in the containers.

Saved settings take priority over `DATABASE_URL` (including `.env`). Only absence
of saved settings enables environment fallback; connection failures or malformed
saved settings do **not** switch to a different database. Blank password retains
the saved password. Settings are stored in `data/database-connection.json` with
owner-only permissions, never returned in API responses or committed to git.
Protect the persistent volume and its backups as secrets (the file is not encrypted).

After saving, run `docker compose restart api worker` to apply the connection.
For a newly provisioned database use `docker compose up -d --force-recreate api worker`
so the API bootstrap initializes the schema. This does not copy existing SQLite
business data or user accounts; migrate these separately before switching an
existing installation. API and worker must share the same settings volume.
Use **Use .env settings** to remove the saved override, then restart both services.
For manual recovery if the remote database is unavailable, remove only
`/app/data/database-connection.json` from the persistent volume and restart.

The named `vizflow-data` volume stores both `vizflow-demo.db` and the connection
settings. Demo remains SQLite irrespective of the primary database and survives
container restarts, rebuilds and recreation. Do not use `docker compose down -v`
unless you intentionally want to delete persistent application/demo data.

### Persistent PDFs and demo data

- Demo database, loaded public examples, simulation inputs and saved predictions:
  `/app/data/vizflow-demo.db` on the `vizflow-data` named volume. Bootstrap only
  seeds a new demo database; restarting does not reset an existing one.
- Prediction management PDFs: saved on first report download beneath
  `/app/data/reports` (`VIZFLOW_REPORTS_DIR`), on the same persistent volume.
  Later downloads return the original snapshot. Source databases are isolated,
  and every download still requires access to its saved prediction.
- Solution Overview and A practical guide PDFs, screenshots and page previews:
  included in the web image from `frontend/public/documents`. They remain available
  after restart/recreation without re-running document-generation scripts.
- Offline demo source extracts are packaged in the API image; no external download
  is needed to load examples after restart.

Use `docker compose restart` or `docker compose down` followed by
`docker compose up -d --build` **from the same Compose project directory/name**.
Keep the named volume when upgrading, and back it up before migration. Changing
the Compose project name selects a different volume unless the existing volume is
explicitly reused. `down -v`, Docker volume deletion/pruning, and Demo setup's
explicit delete/recreate controls are destructive operations, not restarts.
Local development uses `data/reports` by default. Back up this directory and the
demo SQLite database together; PDFs already downloaded to your computer remain
there independently of Docker.
