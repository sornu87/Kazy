> **Suspensão de segurança:** instruções operacionais históricas. Não executar até autorização e encerramento da investigação Defender; ver [Security Hardening](22-security-hardening.md).

# Kazy — Local Docker deployment and DevOps
Development / fictional data only. Covers the React Native Expo Web build, Django REST Framework (Sprint 3), PostgreSQL and automated validation. No cloud account or paid third-party service is configured.

## 1. Windows prerequisites
- Docker Desktop with Linux containers and WSL 2, running before executing commands. See official Windows requirements: https://docs.docker.com/desktop/setup/install/windows-install/
- Git for Windows and access to the private GitHub repository. Node.js and Python are not needed on the host for Docker Web; they run inside build/API containers.
- Current Docker Compose v2 plugin supporting `up --wait`, `depends_on.condition`, and `compose cp`. Run `docker compose version` and update Docker Desktop if commands are unavailable. Ports 8080 and 8000 must be free, or configure KAZY_WEB_PORT/KAZY_API_PORT before deployment.

## 2. First deployment (PowerShell)
```powershell
git clone -b feature/docker-local-ci https://github.com/sornu87/Kazy.git
cd Kazy
powershell -NoProfile -File .\scripts\local.ps1 -Action Up -OpenBrowser
```
If you already cloned the repository, work in that clone after fetching the branch and committing/stashing any local changes.
The process-only execution policy applies to this reviewed project script, not Windows' permanent security policy.

The script generates a private ignored `.env` **only if missing**, with independent local random database password, Django secret, document encryption key and demo password. It refuses to create new secrets over a detected existing PostgreSQL volume for this project. It opts into local simulated OTP and a fictional seed. Do not reuse development settings/credentials in production.
It builds the Expo Web static assets, starts PostgreSQL and applies Django migrations, seeds an empty database once, then starts the Nginx gateway and waits for readiness. Existing database/users/approvals are not re-seeded or overwritten. First build needs internet access to container/package registries and may take a few minutes.

- App: **http://127.0.0.1:8080**.
- Health/readiness: http://127.0.0.1:8080/api/v1/ready.
- API (direct development alternative): http://127.0.0.1:8000/api/v1/health.
- PostgreSQL is only inside the Docker network; no port 5432 exposed.

### Test accounts
Use the password saved locally in `.env`:
```powershell
Get-Content .env | Select-String '^KAZY_DEMO_PASSWORD='
```
Use only the fictional phone numbers below; never send the password to anyone or to GitHub.
| Account | Number |
|---|---|
| Customer | 840000001 |
| Professional Amélia | 840000002 |
| Professional Mateus | 840000003 |
| Professional Albertina | 840000004 |

Enter phone and password, select **Usar código de demonstração**, then **Confirmar**. No SMS is sent. Log out to switch roles. On an older database, seed is skipped, so use your existing account/password. If your existing .env does not enable the sandbox, the script deliberately preserves the file; enable KAZY_SMS_BACKEND=development and KAZY_DEV_OTP=1 only for fictional testing. For a completely empty DB, set KAZY_SEED_DEMO=1 and a local password.

## 3. Architecture
```mermaid
flowchart LR
  B[Browser 127.0.0.1:8080] --> W[Nginx / Expo Web static build]
  W -->|same origin /api/v1| A[Django REST Framework :8000]
  A --> D[(PostgreSQL :5432 / persistent volume)]
```
Expo build URL is relative `/api/v1`, so the browser sends requests to the same Nginx origin, not an inaccessible Docker service name. Nginx resolves the API service via Docker DNS. Compose publishes ports strictly to IPv4 loopback; no LAN/public exposure, no real SMS. Mobile native preview remains separate (Expo Go/dev build + reachable API); Docker's web container is not an APK/iOS build. Web uses a development Django server, not production WSGI deployment. Health checks depend on DB and API readiness; `/health` is liveness and `/ready` is database readiness. The named volume preserves PostgreSQL when containers are recreated.

## 4. Daily operations (PowerShell)
Run scripts with the same reviewed-project invocation (example):
```powershell
powershell -NoProfile -File .\scripts\local.ps1 -Action Status
powershell -NoProfile -File .\scripts\local.ps1 -Action Test
powershell -NoProfile -File .\scripts\local.ps1 -Action Logs
powershell -NoProfile -File .\scripts\local.ps1 -Action Backup
powershell -NoProfile -File .\scripts\local.ps1 -Action Update
powershell -NoProfile -File .\scripts\local.ps1 -Action Stop
```
- Up: build, migrate, start, wait, health-check. Stop: removes containers, **retains data**.
- Update: requires a clean source tree, backs up the DB, pulls the current tracked branch using fast-forward only, rebuilds, applies migrations and checks readiness. It does not merge or switch branches; on failure inspect logs, restore from backup if migration changes are incompatible. No automatic database rollback. Back up/retain the separate .env document key securely; losing the key makes encrypted files unrecoverable.
- Backup: pg_dump custom archive copied to ignored `local-data/` folder; no password printed. Protect files; they're not encrypted by the backup command. Restore into a separate test DB first, using matching app/schema and key; don't overwrite active DB automatically.
- Test: Django check, migration drift and backend unit tests on isolated Django test DB in the API container. CI runs the full browser journey.
- Direct Docker equivalent after .env has been configured: `docker compose up -d --build --wait`, `docker compose ps`, `docker compose logs -f`, `docker compose down`. Do not use `down -v` on your local stack; it deletes the data volume.
- If changing the DB password in .env after PostgreSQL initialization, the existing DB password does not automatically change. Restore prior credentials; do not delete the volume to troubleshoot.
- If a port is busy, set KAZY_WEB_PORT or KAZY_API_PORT in .env and restart. API calls through the web gateway are unaffected by host port changes.

## 5. Automated CI / deployment workflow
GitHub Actions triggers:
| Workflow | Trigger | Checks |
|---|---|---|
| Validate planning baseline | Push / PR | Docs, API contract/backlog coverage, Compose safety checks, PowerShell script syntax |
| Backend smoke tests | Push / PR | Django tests, migration drift, container-based PostgreSQL |
| Mobile Expo validation | Relevant push / PR | JS tests, Expo dependency compatibility, Android/iOS/Web bundle export, 20-screen visual regression |
| Docker full-stack deployment and integration | Relevant push / PR, manual Run workflow | Compose validation/build, isolated deployment, service health, PostgreSQL tests/migrations, Playwright client/professional OTP and booking journey **through the Docker web gateway**, database persistence after container teardown/recreation |

CI deploys only an ephemeral stack on a hosted runner, using fictional accounts, no actual third-party credentials, and deletes **only its isolated CI volume**. The local Windows script retains your data. GitHub-hosted runners cannot deploy to your personal computer without an authorised runner or network access. No unattended access to your PC, GitHub runner registration, public server, cloud deployment, package registry publishing or real SMS activation has been performed. Local deployment is deliberately user-initiated; `Update` is the repeatable CD step. A dedicated self-hosted runner or staging host can be designed later after explicit approval, branch protection, least-privilege isolation and secrets governance.

## 6. Scope / production gaps
Local-only, fictional data, HTTP loopback. No native installation on device, external SMS, payments or production hosting. Before production: TLS, WSGI/ASGI, image digest pinning/scanning, production secret manager, document malware/quarantine/retention, monitoring, rate limits across replicas, protected release approvals and proven restore. Initial container build and Windows execution require Docker Desktop; if Docker unavailable in the development executor, use actual GitHub Actions evidence for Docker validation and do not claim local Windows execution.

## 7. Validation evidence
- 23/23 Django tests passed locally against SQLite and PostgreSQL 16.2, including readiness failure redaction, one-time seeding without password/approval resets, and rejection outside the explicit sandbox.
- 10/10 JavaScript tests passed. Expo Web exported using relative /api/v1; Playwright passed the full customer/professional OTP booking and status history journey through a local test reverse proxy and real PostgreSQL.
- The Compose schema was parsed and safety invariants verified; the actual Docker/Nginx build and Compose startup are validated by the GitHub workflow, not by the executor (Docker executable/daemon absent). The Windows script is syntax-checked in CI; no execution on the owner's PC was performed.
