# Final Docker validation

Run this checklist once Docker Desktop and the Docker Compose plugin are installed and Docker Desktop is running. Run commands from `D:\Finpilot` in PowerShell.

## 1. Check Docker

```powershell
docker --version
docker compose version
```

## 2. Configure local values and build

```powershell
Copy-Item .env.example .env
docker compose config
docker compose build
```

The example credentials are for local development only. Do not use them in a shared environment.

## 3. Start and inspect services

```powershell
docker compose up
```

In another PowerShell window:

```powershell
Invoke-WebRequest http://localhost:8000/healthz
Invoke-WebRequest http://localhost:8000/readyz
Invoke-WebRequest http://localhost:3000
docker compose ps
```

Expected responses: HTTP 200 from `/healthz`, `/readyz`, and the web page; the API and database should show healthy in `docker compose ps`.

## 4. Check logs and stop

```powershell
docker compose logs --tail 100 api db web
```

Stop the services with `Ctrl+C`, or from another window:

```powershell
docker compose down
```

`docker compose down -v` also deletes the local PostgreSQL data volume. Use it only when you intentionally want to erase that development database.

## 5. Run project checks

```powershell
Set-Location apps/api
python -m pytest
ruff check .
ruff format --check .
mypy src/finpilot
Set-Location ../..

Set-Location apps/web
npm ci
npm run lint
npm run typecheck
npm run build
Set-Location ../..
```

## Troubleshooting

- If a port is busy, stop the process using port `3000`, `8000`, or `5432`, then retry.
- If the API is unhealthy, check `docker compose logs api db`; `/readyz` requires PostgreSQL to be ready.
- If the web image has stale dependencies after package changes, rebuild with `docker compose build --no-cache web`.
