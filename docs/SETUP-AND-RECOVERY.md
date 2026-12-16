# VizFlow OpsSim — setup, daily use and recovery

Business-user edition · 17 December 2026

Repository: https://github.com/pswarupmishra/Prod-Simulator

This guide covers Windows with WSL2 and a Red Hat Enterprise Linux (RHEL) server.
Copy one command block at a time into the named terminal. Do not type the ``` marks.
An IT administrator should perform operating-system installation, server access,
firewall, HTTPS, backups/restoration and PostgreSQL work. Business users can then
operate the application in a browser. This is a Docker Compose deployment guide,
not an OpenShift/Podman deployment or a production security certification.

## Before you start — five checks

1. Obtain GitHub repository access and approval to install Docker. Docker Desktop
   licensing may require an organizational subscription; ask IT.
2. Use a machine with sufficient memory and free disk. As a **starting recommendation,
   not a measured minimum**, reserve 16 GB RAM and 30 GB free disk for Docker,
   images, AI weights, data and backups. IT should size for the intended workload.
3. Allow outbound access for GitHub, container registries, Python/npm packages,
   PyTorch wheels and the AI checkpoint host. The first build/download may take a
   long time. An offline server needs IT to stage approved images and model files.
4. Choose one permanent installation folder and keep using it. Changing folder/
   Compose project name can select a different, empty data volume.
5. Local laptop data is **not** copied into GitHub or a new Docker installation.
   New installations receive starter data; load the public demo packs afterwards.

## A. Windows laptop — WSL2 setup

### A1. Install Ubuntu in WSL2 (Windows PowerShell, Administrator)

```powershell
wsl --install -d Ubuntu
```

Restart Windows if asked. Open Ubuntu from Start and create its Linux username
and password. These are not your VizFlow login. In PowerShell run:

```powershell
wsl --update
wsl --list --verbose
```

Expected: Ubuntu shows VERSION **2**. If it shows 1, run:

```powershell
wsl --set-version Ubuntu 2
```

### A2. Install and open Docker Desktop (Windows)

Use the official Docker Desktop installer. Enable the WSL2 backend and Ubuntu
integration in Docker Desktop Settings. Use Linux containers. Leave Docker Desktop
running. Do not install a second Docker engine inside Ubuntu for this setup.
In the **Ubuntu terminal**, run:

```bash
docker version
docker compose version
```

Expected: client **and server** details, plus a Compose version. If the server
cannot be reached, start Docker Desktop and check Ubuntu integration before continuing.

### A3. Download the application (Ubuntu terminal)

```bash
sudo apt update
sudo apt install -y git nano
mkdir -p "$HOME/projects"
cd "$HOME/projects"
git clone https://github.com/pswarupmishra/Prod-Simulator.git
cd Prod-Simulator
```

If this folder already exists, **do not clone again**: open it and follow section G
for updates. Use approved GitHub sign-in; never paste a token into the clone URL.
Keep the project in Ubuntu's filesystem, not `/mnt/c`.

Continue with section C. Commands there use `docker compose` without `sudo` on WSL.

## B. Red Hat Enterprise Linux server — IT-assisted setup

### B1. Confirm the server and approved container engine

Ask IT for a maintained RHEL release, administrator access, a permanent deployment
account/folder, and Docker Engine with the Compose plugin. Check:

```bash
cat /etc/redhat-release
uname -m
```

Start with Linux x86_64 CPU inference. The app auto-selects the Linux AI backend;
no Mac/MLX installation is needed. CPU predictions can be slow. GPU setup is optional
and requires a separate IT-managed NVIDIA configuration.

RHEL commonly uses Podman. **Do not remove Podman/runc or replace an existing
container stack on a shared server.** IT must assess conflicts and support policy.
This repository's instructions target real Docker Engine/Compose, not a
`podman-docker` compatibility alias. Red Hat's native container support and Docker
CE support are separate arrangements; IT must approve the choice.

### B2. Install Docker on a clean, IT-approved host (administrator only)

Use Docker's current RHEL instructions, linked at the end. On a compatible clean
host, IT can run:

```bash
sudo dnf install -y git nano dnf-plugins-core
sudo dnf config-manager --add-repo https://download.docker.com/linux/rhel/docker-ce.repo
sudo dnf install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo docker version
sudo docker compose version
sudo docker run --rm hello-world
```

Accept package signing keys only after IT verifies their fingerprint against the
official Docker documentation. Repository syntax/support can vary by RHEL release;
if a command fails, stop and ask IT rather than disabling security controls.
Keep SELinux enforcing. Do not disable the firewall, use privileged containers or
grant everyone Docker access. Docker group membership is effectively root access;
the commands below use `sudo` instead of adding users to that group.

### B3. Download into the permanent deployment account's folder

Log in as that account (not an ad-hoc account you later delete):

```bash
mkdir -p "$HOME/projects"
cd "$HOME/projects"
git clone https://github.com/pswarupmishra/Prod-Simulator.git
cd Prod-Simulator
```

Use this same account/folder for subsequent operations. In sections C–H,
**prefix every `docker compose` command with `sudo` on this RHEL setup**.

### B4. Safe browser access

For a private demonstration, ask IT to restrict server port 8080 to loopback or
approved management clients. The supplied Compose file publishes the web port on
all server interfaces by default; it is not an Internet-ready deployment.
An SSH tunnel avoids opening browser access to the whole network. On your laptop,
in PowerShell/terminal, replace the example login/host with details supplied by IT:

```text
ssh -L 8080:127.0.0.1:8080 deployment-user@server-name
```

Leave that window open, then use http://localhost:8080/#workbook on your laptop.
The server itself must also be firewall-restricted; an SSH tunnel does not change
the Compose port binding. For shared use, IT must configure HTTPS, an approved
hostname, trusted-network access, reverse proxy and `VIZFLOW_SECURE_COOKIES=true`.
Do not enable secure cookies for plain HTTP testing: sign-in cookies will not work.

## C. First-time application configuration and start (both platforms)

### C1. Create settings — new installation only

From the `Prod-Simulator` directory:

```bash
cp -n .env.docker.example .env
nano .env
```

`cp -n` does not overwrite an existing settings file. In nano, edit, then press
Ctrl+O, Enter to save and Ctrl+X to exit.

- Set `VIZFLOW_BOOTSTRAP_PASSWORD` to a unique 12–128 character temporary password
  **before first startup**. Do not email your chosen private password or commit `.env`.
- Keep `VIZFLOW_AI_BACKEND=auto` and `VIZFLOW_AI_DEVICE=auto` for the CPU baseline.
- Keep `VIZFLOW_MODEL_CHECKPOINT=` blank unless IT has mounted an approved checkpoint.
- Keep `VIZFLOW_MODEL_ALLOW_DOWNLOAD=true` for online setup.
- Leave the supplied container SQLite database URL unchanged for a demo.
- Leave `WEB_PORT=8080`, or choose 8081 if IT says 8080 is occupied.

### C2. Build and start

```bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 api
```

RHEL: use `sudo docker compose ...`. Wait for api/web to be healthy and worker
running. There is no fixed completion time: the first build downloads large packages.
Do not repeatedly delete/recreate the stack while it is building.

### C3. Open and sign in

WSL: open http://localhost:8080/#workbook in Windows. RHEL: use the tunnel or HTTPS
address supplied by IT. If you changed the port, use the matching port in the URL.

Username: **superadmin**. Password: your configured bootstrap password. If you did
not change the supplied example, the default is **ChangeMe@123!**. Change it at
first sign-in and keep it private. This default is only for a new installation;
changing `.env` later does **not** reset an existing user's password. Five failed
sign-ins trigger a 15-minute lockout; do not keep retrying or delete the database.

### C4. Prepare the AI download (recommended)

```bash
docker compose exec api python -m vizflow.cli.prepare_model --download
```

Wait for completion. First use downloads several GB; network access and memory are
required. Weights are cached for later restarts. The setup needs no separate host
Python/Node installation. CPU inference is slower than GPU inference.

## D. Set up all five-source public demos — browser steps

1. Sign in as superadmin; open **Admin settings**, choose **Demo**. This changes
   which database you are viewing; it does not copy or delete records.
2. Open **KPI configuration → Simulation Variables**. Ensure the maximum X and
   Y counts are both at least **3**; save a configuration version if needed. The
   starter demo can have a Y limit of 2, which the six-KPI loader deliberately respects.
3. Open **Admin settings → Demo setup**.
4. Click **Load public-data examples** for the steel-energy pack.
5. Click **Load cross-industry demos** for bike sharing, building energy, Beijing
   air quality and interstate traffic. Wait for each success message.
6. The two packs together provide **9 scenarios, 54 KPIs, 9 mappings, 27 historical
   datasets, 45 simulations and 180 named input runs** (starter records may add to
   the displayed total). Repeating either load is safe: existing records are retained.
7. Open Workbook, select workspace **Production**, site **PUBLIC-UCI**, then a process
   and its matching reference plant. Example: **Demand Planning / DAEWOO-Reference**;
   another is **Air quality outlook / Beijing-Aotizhongxin**.
8. Inspect KPI Library, KPI Mapping, Scenario Creation, Data Creation and Simulations
   Creation. Open **Simulation List**, expand a simulation's saved runs, open **Data**
   and select **Run prediction**. The loader creates inputs, not fabricated predictions.
9. Review Predictions, Graph and Report. Validation and Segment analysis are available
   for historical checks. These interactive analysis results are session-only, unlike
   saved prediction runs. A downloaded management PDF is also saved server-side on
   first download. Documentation includes Solution Overview and A practical guide PDFs.

These are attributed public reference datasets, not JSW plant measurements. Hypothetical
input sensitivities are not proven causal effects or guaranteed operating savings.

## E. What persists — and what does not

| Item | Stored where | Restart / normal down then up |
| --- | --- | --- |
| Demo data, KPIs, mappings, scenarios, saved inputs and predictions | `vizflow-data` volume: `/app/data/vizflow-demo.db` | Retained |
| Primary SQLite data, named users and access settings | Same volume: `/app/data/vizflow.db` | Retained |
| Saved external PostgreSQL connection settings | Same volume: `/app/data/database-connection.json` | Retained; contains secrets |
| Downloaded management PDF snapshots | Same volume: `/app/data/reports` | Retained; authorization still checked |
| Guide PDFs and screenshots | Built into the web image | Available after restart/rebuild from this release |
| Downloaded AI weights | Separate `vizflow-model-cache` volume | Retained |
| Unsaved edits, open-dialog analysis and pinned tooltips | Browser session | Not guaranteed; save inputs/predictions first |
| Files downloaded to your laptop | Laptop Downloads folder | Independent of Docker; back up separately |

Docker volumes are storage cupboards outside disposable containers. **A volume is
not a backup**: disk failure, machine loss or volume deletion can still lose data.
Use the same Compose project/folder and Docker context every time. Never use
`docker compose down -v`, volume prune/delete, Docker Desktop factory reset,
WSL unregister or Demo setup's destructive delete/recreate buttons to fix an ordinary
startup problem. GitHub contains code/examples, not your live database or passwords.

External PostgreSQL, if configured, stays on its separate server. Its database,
users and backups must be managed by IT there; backing up this Docker volume does
not back up the external PostgreSQL data. Switching databases is not migration.

## F. Daily start, stop and restart

Open the same project folder. On WSL, start Docker Desktop first.

```bash
docker compose up -d
```

To restart containers, retaining data:

```bash
docker compose restart
```

To stop for the day without removing containers:

```bash
docker compose stop
```

If you already ran normal `docker compose down`, simply run `docker compose up -d`
from the same folder: the retained volume is reused. There is no need to reload demos.
When `.env`/Compose settings change, use `up -d --force-recreate`, not just restart.

## G. Backup before updates, and update safely

Ask users to save work and sign out. From the original project folder, replace the
example date below with today's date/time to make a **new, unique backup folder**:

```bash
umask 077
mkdir -p backups
docker compose stop
docker compose cp api:/app/data backups/backup-2026-12-17-0900
```

RHEL: prefix Docker commands with `sudo`. This copies the stopped API container's
data directory, including both SQLite databases, report files and connection settings.
**Check the folder exists and contains `vizflow-demo.db` before continuing.**
If containers were removed with `down`, first use `up -d`, then stop and copy.
Never copy a live SQLite database while the app/worker are writing to it.

Store this backup plus a separate protected copy of `.env` **off this machine** in
IT-approved encrypted storage. Restrict access: backups contain user/password hashes,
business data, reports and potentially PostgreSQL credentials. Do not email them or
push them to GitHub. Ask IT to schedule backups and test a restore on an isolated
installation. Model weights can be downloaded again; back them up only if offline
recovery is required. Ask IT to retain release/commit information with each backup.

Then update and start:

```bash
git pull --ff-only origin main
docker compose up --build -d
docker compose ps
```

If Git reports local changes, stop and ask IT—do not reset/delete files to force an
update. If a migration fails, retain the volume/backup and contact IT. Do not run an
older app against a migrated database without a compatible restore plan.

## H. Docker is down, data looks missing, or a brand-new demo is needed

### H1. Docker/app stopped, but storage was not deleted

Start Docker Desktop (WSL), or have IT run `sudo systemctl start docker` (RHEL).
Open the **original** folder and run `docker compose up -d`. Sign in with the existing
password, select Demo and the correct workspace/site/process/plant. Existing data
should return. If not, check the project name/Docker context and mode before loading
or recreating anything. IT should inspect volumes/logs; do not initialize over missing data.

### H2. Restore your exact previous data from backup (IT only)

1. Keep the original volume untouched if it still exists; record the Docker project
   and old app release. Make an additional backup before attempting recovery.
2. Provision an isolated recovery installation using the compatible saved app release.
3. Stop API, worker and web. Restore the **contents** of the backed-up `data` folder
   into the recovery stack's data volume at `/app/data`, retaining file ownership
   and permissions. Include SQLite WAL/SHM files if present in the stopped backup.
4. Restore the matching `.env` securely; PostgreSQL needs its own database restore
   from the DBA. Check saved connection settings before starting.
5. Start the recovery stack; verify sign-in, contexts, dataset/run counts and sample
   saved reports. Only then switch users to it under the approved recovery plan.

Do not ask a nontechnical user to overwrite a volume. A fresh public demo is **not**
a substitute for restoration of manually entered business data or previous predictions.

### H3. No old volume/backup, or a separate demo from scratch is wanted

For a new machine, follow A or B, then C and D. On the **same** machine, keep the
existing installation untouched. Create a separate project directory with a new name:

```bash
cd "$HOME/projects"
git clone https://github.com/pswarupmishra/Prod-Simulator.git Prod-Simulator-FreshDemo
cd Prod-Simulator-FreshDemo
cp -n .env.docker.example .env
nano .env
```

Use a new bootstrap password and `WEB_PORT=8081`. Stop the old stack first, because
the API's local port 8000 otherwise conflicts. Then:

```bash
docker compose -p vizflow-fresh-demo up --build -d
```

Use **`docker compose -p vizflow-fresh-demo ...` for every command on this new stack**,
including model preparation, backup, stop and updates. This fixed project name gives
it separate volumes. Open http://localhost:8081/#workbook (or ask IT for a matching
server tunnel). Complete first sign-in and **all steps in D**, including X/Y limits.
This recreates source examples and inputs; old custom records, users and predictions
cannot be recovered from GitHub. Run new predictions to create new results/PDFs.

## I. Quick problem checklist

| What you see | What to do |
| --- | --- |
| Cannot connect to Docker | Start Desktop/engine; check WSL integration; ask IT before reinstalling |
| Page does not open | Check `docker compose ps`, port, correct server/tunnel and firewall |
| Login fails | Use the existing password; bootstrap variable only applies first time; wait out lockout |
| Demo loader says X/Y limit too small | Set both limits to at least 3 in Demo KPI configuration |
| Simulation list visible, but KPIs empty | Check Demo mode and matching workspace/site/process/plant; refresh once |
| Model download/prediction fails | Check network/proxy, memory/disk and API logs; prepare model again |
| PostgreSQL unreachable | Ask DBA/IT; do not delete saved settings merely to make another database appear |
| Data missing after moving folders | Return to original project/context; ask IT to locate its retained volume |

Use `docker compose logs --tail=100 api worker web` for support. Logs may contain
project details; share only through approved channels and remove secrets first.

## Official installation references and test scope

- [Microsoft: install WSL](https://learn.microsoft.com/windows/wsl/install)
- [Docker: Windows installation](https://docs.docker.com/desktop/setup/install/windows-install/)
- [Docker: WSL2 backend](https://docs.docker.com/desktop/features/wsl/)
- [Docker: install Engine on RHEL](https://docs.docker.com/engine/install/rhel/)
- [Red Hat: building, running and managing containers](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/building_running_and_managing_containers/)

Application tests cover repeated bootstrap preserving all 45 public simulations,
180 input runs, 27 datasets and report files, plus source switching and report storage.
This release was developed/tested on macOS; a live Docker/WSL/RHEL deployment was
not executed here. IT should perform a pilot and backup/restore check before wider use.
