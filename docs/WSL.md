# Run VizFlow OpsSim on Windows with WSL2

For the full business-user walkthrough (including RHEL, public demo loading,
PDF persistence, backups and recovery), use [Setup and recovery](SETUP-AND-RECOVERY.md).

## 1. Install WSL2 and Ubuntu

In **Windows PowerShell as Administrator**:

```powershell
wsl --install -d Ubuntu
```

Restart Windows if requested. Open Ubuntu, finish installation and create your
Linux username/password. In PowerShell check and update WSL:

```powershell
wsl --update
wsl --list --verbose
```

Ubuntu must show version **2**. If it shows 1:

```powershell
wsl --set-version Ubuntu 2
```

## 2. Install Docker Desktop on Windows

Install from <https://www.docker.com/products/docker-desktop/> and start Docker
Desktop. Enable its **WSL 2 engine/backend** and **Ubuntu WSL integration** in
Settings (the settings location varies by Docker Desktop version). Use Linux
containers. Follow your organization's Docker licensing and installation policy.
Do not also install a competing Docker daemon inside Ubuntu.

In the **Ubuntu terminal**, verify:

```bash
docker version
docker compose version
```

If the server is unavailable, start Docker Desktop and check Ubuntu integration.
Docker supplies Python/Node inside images; no native Python/Node setup is needed.

## 3. Clone the repository inside Ubuntu

```bash
sudo apt update
sudo apt install -y git
mkdir -p "$HOME/projects"
cd "$HOME/projects"
git clone https://github.com/pswarupmishra/Prod-Simulator.git
cd Prod-Simulator
```

Use the Ubuntu filesystem rather than `/mnt/c` for the repository. If GitHub
requests authentication, use your approved GitHub credential method; a GitHub
account password is not a Git HTTPS access token. Repository access is required.

## 4. Configure Docker settings

For a **fresh clone without an existing .env**:

```bash
cp .env.docker.example .env
nano .env
```

For an existing installation edit its `.env` instead of overwriting it. Keep
`VIZFLOW_MODEL_CHECKPOINT=` empty: a Mac/Windows host path does not exist inside
the Linux container. CPU inference is the default; no NVIDIA GPU is required.
`VIZFLOW_MODEL_ALLOW_DOWNLOAD=true` enables the first checkpoint download.
Allow several GB of download/cache space and sufficient memory/disk for Docker,
the model, and data. CPU inference can be slow. Corporate proxies/firewalls must
allow image/package/checkpoint downloads.

## 5. Build and start

From the repository directory in Ubuntu:

```bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 api
```

Wait for healthy services. Open **<http://localhost:8080/#workbook>** in Windows.
If port 8080 is busy, set `WEB_PORT=8081` in `.env`, rerun the start command and use
<http://localhost:8081>. Do not expose this HTTP development setup to the Internet.
For a hosted installation use HTTPS and secure cookies.

## 6. First sign-in

- Username: `superadmin`
- Default bootstrap password: `ChangeMe@123!`
- Change the temporary password on first sign-in. Prefer a unique
  `VIZFLOW_BOOTSTRAP_PASSWORD` (12–128 characters) before the very first startup.
- Changing the environment variable does **not** reset an existing account.
  Existing installations use their current password.

## 7. Prepare the AI model and try the workflow

Optional cache preparation (otherwise the first prediction downloads it):

```bash
docker compose exec api python -m vizflow.cli.prepare_model --download
```

1. In **Admin settings**, choose **Demo**; in **Demo setup**, create demo data if
   needed. Recreating demo data deletes existing demo records, so do that only
   intentionally.
2. Select Workspace, Site, Process and Plant. Workbook links to the setup stages.
3. Create/select a scenario dataset, simulation group, simulation and simulation
   run. Configure periods and supply future X predictor values.
4. In **Simulation List → run Data**, run a prediction. Previous prediction runs
   are retained. Use Data/Predictions, graphs, PDF reports and Correlation tabs.
5. In **Segment analysis**, set historical window percentage and periods to
   predict. Run validation, then choose a segment and multiple X/Y KPIs. The
   rolling model uses preceding actual Y plus actual held-out X; held-out Y is
   used only for evaluation. Results in this tab are currently session-only and
   are lost when the dialog closes. Hover or use arrow keys on charts; click to
   pin a tooltip and Escape to clear it.

## 8. Persistence and external PostgreSQL

`vizflow-data` persists the primary SQLite database, **vizflow-demo.db**, and saved
PostgreSQL settings. `vizflow-model-cache` persists downloaded weights. Restart,
rebuild and normal `docker compose down` retain volumes. **Do not run
`docker compose down -v`** unless you intend to delete these persistent volumes.
Local laptop databases are not in GitHub or copied into new containers.

PostgreSQL is external, not a Compose service. Superadmin can enter its reachable
hostname/IP, port, DB, credentials and TLS mode in **Admin settings**. Test and
save, then `docker compose restart api worker`. Saved settings override `.env`;
an unavailable configured server does not silently fall back. Only removal/absence
of saved settings permits environment fallback. Demo always remains SQLite.
Moving existing SQLite data/users to PostgreSQL is a separate migration operation.

## 9. Update, stop and troubleshoot

```bash
git pull --ff-only origin main
docker compose up --build -d
docker compose logs --tail=100 api worker
docker compose down
```

If a model path fails, clear `VIZFLOW_MODEL_CHECKPOINT` and recreate the services
with `docker compose up -d --force-recreate api worker`. `restart` alone does not
reload changed Compose environment settings. If downloads fail, check proxy,
internet access, cache space and the API logs; use the preparation command again.
If memory is exhausted, increase Docker/WSL resources or reduce periods/context.
Optional NVIDIA deployment is documented in the repository README; CPU setup is
the simplest baseline. This release was tested on macOS with live model inference;
the Docker/WSL runtime was not executed on the development machine.

Official setup references: [Microsoft WSL installation](https://learn.microsoft.com/windows/wsl/install),
[Docker Desktop WSL backend](https://docs.docker.com/desktop/features/wsl/).
