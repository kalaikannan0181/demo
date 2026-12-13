# Docker & Staging Containers

## What It Does

Packages the VAEL FastAPI backend (`backend/Dockerfile`) and React Vite frontend (`Dockerfile.frontend`) into reproducible non-root containers orchestrated alongside PostgreSQL 16, Redis 7, Nginx, and optional Prometheus (`docker-compose.yml`).

## Implemented Files & Security Design

- `.dockerignore`: Excludes `.git`, `node_modules`, `.venv`, `.env`, `backend/.env`, `dist`, `backend/uploads`, `*.db`.
- `backend/Dockerfile`: Python `3.12-slim` image running under non-root UID `10001` (`vael`), no `--reload`, `SIGTERM` graceful stop, `HEALTHCHECK` against `/api/v1/health/live`.
- `Dockerfile.frontend`: Two-stage build (`node:22-alpine` + `pnpm install --frozen-lockfile` + `pnpm build` -> `nginxinc/nginx-unprivileged:1.27-alpine` on port `8080`). No `node_modules` or secrets exist in the final image.
- `docker-compose.yml`: Runs `postgres` (no host port exposed), `redis`, one-shot `migrate` (`alembic upgrade head`), `backend-1`/`backend-2`/`backend-3`, `frontend`, and `nginx` (`8080:80`).

## Windows PowerShell Commands

```powershell
# Validate Compose YAML syntax and resolved services
docker compose config

# Build all staging images
docker compose build

# Start staging stack (PostgreSQL + Redis + 3 FastAPI instances + Frontend + Nginx)
docker compose up -d

# Inspect status and logs
docker compose ps
docker compose logs -f nginx backend-1

# Stop containers WITHOUT deleting persistent volumes (customer/catalog data preserved)
docker compose down
```

> [!CAUTION]
> Avoid `docker compose down -v` unless you intentionally want to wipe the named `vael_pg_data` and `vael_redis_data` volumes.
