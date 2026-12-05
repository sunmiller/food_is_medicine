# Dependency Vulnerability Triage

## Project-specific dependency notes

Last checked: 2026-11-17.

- `python-jose==3.5.0` was removed from `requirements.txt`. CVE-2026-85394 affects versions through 3.5.0, and a source search found no use of `jose` in this project or installed-package dependents. No fixed PyPI release was available when checked, so removal was preferred to an unverified upgrade.
- `authlib==1.6.1` was updated to `authlib==1.9.8`. Version 1.6.1 was affected by multiple advisories; 1.9.8 was the latest PyPI release checked, and OSV returned no advisories for that version. The app uses Authlib's Starlette OAuth client for Google sign-in (`authorize_access_token` and `parse_id_token`).
- `starlette==0.47.3` was updated to the CVE-2026-54283 fix, `1.3.1`. FastAPI 0.116.1 required `starlette<0.48.0`, so FastAPI was raised to 0.133.0, whose published requirement allows Starlette `>=0.40.0` without that upper bound. OSV returned no advisories for either selected version. The app has no direct `request.form()` calls, but the dependency was updated because the vulnerability affects Starlette/FastAPI form parsing.
- The previous `python:3.11-slim-bookworm` image included Debian's `perl-base`. CVE-2026-57433 is fixed in Bookworm at `5.36.0-7+deb12u4`. The previous Dockerfile upgraded and checked that package; the Python 3.15 Trixie image no longer includes that explicit upgrade or check. Scan the current image separately; the old Bookworm threshold does not establish Trixie's security status.
- The local virtual environment was updated to Authlib 1.9.8 and `python-jose` was uninstalled. The focused Google OAuth tests passed:

  ```powershell
  .\.venv\Scripts\python.exe -m unittest discover -s tests -p test_google_user.py
  ```

- `pip check` reported existing LangChain dependency conflicts (`langchain-classic` and `langgraph-prebuilt` versus the installed `langchain-core` and `langchain-text-splitters`); these were not part of the Authlib update.
- Authlib 1.9.8 emitted a non-fatal deprecation warning for its `httpx` integration, recommending `httpx2`.

## Future triage and deployment

1. Verify the affected and fixed version ranges using the advisory source (for example, OSV) and confirm the candidate release exists on PyPI.
2. Search project source for direct use and inspect installed-package dependents before deciding whether to upgrade or remove a dependency.
3. Pin the verified version in `requirements.txt`, update the project environment, and run the narrowest relevant tests.
4. Report unrelated `pip check` findings separately; do not silently broaden the dependency upgrade.
5. Rebuild the Docker image and recreate the service after dependency changes. Updating `requirements.txt` alone does not change an already-built image or running container. For this project:

   ```powershell
   docker build --no-cache -t food-search-api .
   docker compose -f compose.yaml up -d --build --force-recreate app
   ```

   If deploying a registry image, push the rebuilt image, then pull it on the server before recreating the service.

# Prometheus and Grafana Monitoring

## What was added

- Added the pinned `prometheus-client` dependency and an unauthenticated
  `/metrics` endpoint in the FastAPI app.
- Added HTTP request counters and duration histograms by method, route and
  status. Unknown paths are grouped, and Prometheus scrapes are excluded.
- Added search counters and duration histograms for both the form and API,
  distinguishing searches with results, empty results and processing errors.
  Metrics do not include search text or user identifiers.
- Added `compose.yaml` to run the app, Prometheus and Grafana locally, with
  persistent monitoring volumes and ports bound to localhost.
- Added Prometheus scrape configuration and automatic Grafana datasource and
  dashboard provisioning. The dashboard shows request rates, errors,
  latency, search activity and process memory.
- Added focused metrics tests and setup and security guidance in `README.md`.

## Running and validating

1. Add a strong `GRAFANA_ADMIN_PASSWORD` alongside the app settings in `.env`.
2. Run `docker compose -f compose.yaml up --build -d`.
3. Sign in to Grafana at `http://localhost:3000` as `admin` and open the
   **Food Search** dashboard. Prometheus is at `http://localhost:9090`.
   Allow at least two 15-second scrapes for rate graphs.
4. Run the tests with:

   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_*.py'
   ```

The 10 tests passed. An isolated Docker stack using dummy credentials also
verified the app-to-Prometheus-to-Grafana pipeline, dashboard provisioning and
all seven Prometheus expressions. The isolated test resources were removed.

The endpoint must be restricted at the network or proxy layer in production.
The configuration assumes a single app process; multiple workers require
Prometheus multiprocess configuration. Grafana applies the initial admin
password only when its database is first created. Existing `pip check`
LangChain dependency conflicts were not changed by this work. Those environment
findings predate the Python 3.15 upgrade below and do not describe the current
container.

## Ubuntu production monitoring

- The production `docker-compose.yml` retains the existing registry-backed
  `food-search-api` and other services. It adds Prometheus and Grafana with
  persistent named volumes and restart policies. The app has an `app` network
  alias so Prometheus can scrape `app:8000` every 15 seconds.
- Keep the entire `monitoring/` directory alongside the production Compose
  file on the server. It contains the Prometheus scrape configuration and
  Grafana's provisioned datasource and Food Search dashboard.
- Set a strong `GRAFANA_ADMIN_PASSWORD` in the server's `.env`, deploy the
  updated app image, then start monitoring from the existing deployment
  directory:

  ```bash
  docker compose -f docker-compose.yml up -d prometheus grafana
  ```

  This may recreate `food-search-api` to apply its network alias. Use the
  actual production Compose filename if different, and keep the existing
  Compose project name and named volumes when updating the deployment.
- Prometheus and Grafana listen on server localhost ports 9090 and 3000.
  From a workstation, forward Grafana through SSH:

  ```powershell
  ssh -L 13000:127.0.0.1:3000 your-user@your-server
  ```

  Open `http://localhost:13000`, sign in as `admin` using the password set
  when Grafana was first created, and open the Food Search dashboard.
  Check services and logs with `docker compose -f docker-compose.yml ps` and
  `docker compose -f docker-compose.yml logs grafana`; check the Prometheus
  target status if graphs are empty.
- On 2026-12-05, the user confirmed Grafana was up on production and the
  dashboard displayed records. No independent live PostgreSQL, OAuth, or
  OpenAI verification was reported.
- Restrict the unauthenticated app `/metrics` endpoint at the public proxy;
  don't expose the monitoring ports publicly. The production Compose file
  contains hard-coded credentials: do not commit them, and rotate them.

# Python 3.15 and PostgreSQL Driver Upgrade

## Changes for deployment

- Changed the Docker base from `python:3.11-slim-bookworm` to
  `python:3.15-slim-trixie` and removed the Bookworm-specific `perl-base`
  upgrade and minimum-version check. Trixie must be assessed independently
  for OS package vulnerabilities.
- Upgraded and pinned direct dependencies in `requirements.txt`. Changes from
  the previous tracked requirements are:

  | Package | Previous | Current |
  | --- | --- | --- |
  | fastapi | 0.133.0 | 0.165.1 |
  | starlette | 1.3.1 | 1.10.0 |
  | uvicorn | 0.35.0 | 0.55.0 |
  | prometheus-client | not listed | 0.26.0 |
  | pandas | 2.3.1 | 3.1.2 |
  | langchain | 0.3.27 | 1.5.2 |
  | langchain-openai | 0.3.28 | 1.8.7 |
  | langchain-community | 0.3.27 | 0.4.2 |
  | openai | 1.99.1 | 3.63.0 |
  | rich | 14.1.0 | 15.0.0 |
  | python-dotenv | 1.1.1 | 1.2.4 |
  | python-multipart | 0.0.20 | 0.0.34 |
  | authlib | 1.9.8 | 1.9.11 |
  | httpx | 0.28.1 | 0.29.0 |
  | requests | 2.32.5 | 2.34.2 |
  | sqlalchemy | 2.0.43 | 2.1.10 |
  | PostgreSQL driver | psycopg2-binary 2.9.10 | psycopg[binary] 3.3.9 |
  | alembic | 1.16.4 | 1.20.1 |
  | google-auth | unpinned | 2.63.3 |

  Jinja2 and itsdangerous remain at 3.1.6 and 2.2.0 respectively. These are
  direct dependency pins, not a complete lockfile: transitive dependencies and
  the mutable base-image tag can change between builds.
- Replaced psycopg2 with psycopg 3. The shared URL helper maps
  `postgresql://` and legacy `postgresql+psycopg2://` URLs to
  `postgresql+psycopg://`; explicitly configured psycopg 3 URLs remain
  unchanged. `test_db.py` also uses psycopg 3 and no longer prints the database
  URL. Other deployment scripts or services that import psycopg2 must be
  updated separately.
- Added PostgreSQL URL tests and updated the README's database instructions.
  `.gitignore` also excludes virtual environments, IDE settings and `.env`
  files.
- The monitoring additions and their operational constraints are documented in
  the preceding section. The local Compose service is named `app`; Compose
  binds its app, Prometheus and Grafana ports to localhost.

## Verification and production checklist

- The pinned image built locally as `food-search-api:pinned-local`; `pip check`
  found no broken requirements, and all 12 tests in `tests/` passed in the
  Python 3.15 container. The URL tests instantiate SQLAlchemy engines for all
  three PostgreSQL URL forms without connecting to a database.
- A live PostgreSQL connection, real Google sign-in and live OpenAI search were
  not verified as part of this upgrade. Test these with production-equivalent
  configuration and data before rollout; the application tests mock external
  services.
- Scan the rebuilt image and dependencies for vulnerabilities. In particular,
  removing the Bookworm Perl check does not prove that Trixie's packages are
  unaffected.
- Confirm production environment variables and database connectivity from
  inside the container. `localhost` in a container refers to that container,
  not the host. Do not commit credentials.
- Restrict the unauthenticated `/metrics` endpoint at the network or proxy
  layer. The metrics configuration assumes one app process; multiple workers
  require Prometheus multiprocess support. The Docker command trusts forwarded
  headers from any peer, so restrict direct access to trusted reverse proxies.
- Build and deploy the exact image tested in staging, then recreate the
  production service. Keep the prior image available for rollback and monitor
  application errors, searches, sign-in and database persistence after rollout.
