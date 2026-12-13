# Supabase Hosted PostgreSQL, Render & Vercel Production Runbook

## 1. Architecture Overview

- **Frontend**: Vercel (`https://demo-xr6t.vercel.app`) serving the Vite build + `public/images/*` + `public/videos/*` and rewriting `/api/:path*` to Render.
- **Backend**: Render Web Service (`backend/` root, `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips *`, `preDeployCommand: alembic upgrade head`).
- **Database**: Supabase Hosted PostgreSQL (Psycopg 3 `postgresql+psycopg://`, SSL `require`).
- **Media**: Cloudinary (`CLOUDINARY_*` — no ephemeral disk uploads in `APP_ENV=production`).
- **Cache & Pub/Sub**: Managed Redis (`REDIS_URL`).

## 2. Supabase Connection Modes & Two-Role Security

1. **Migration Role (`MIGRATION_DATABASE_URL`)**:
   Use the Supabase direct/session connection string (`postgres` owner role, `sslmode=require`) exclusively for `alembic upgrade head`, one-time seeding, and backups.
2. **Runtime Least-Privilege Role (`DATABASE_URL`)**:
   Run `backend/scripts/supabase_roles.sql` in the Supabase SQL Editor once (with a strong random password) to create `vael_app_runtime` (`NOSUPERUSER NOCREATEDB NOCREATEROLE`). Configure `DATABASE_URL` with `vael_app_runtime` on the Supabase **Transaction Pooler (`*.pooler.supabase.com:6543`)** alongside:
   - `DATABASE_SSL_MODE=require`
   - `DISABLE_PREPARED_STATEMENTS=true` (`prepare_threshold=None` in Psycopg 3 avoids PgBouncer transaction pooler errors)
   - `DB_POOL_SIZE=5`, `DB_MAX_OVERFLOW=10`, `DB_POOL_RECYCLE=1800`

## 3. Schema Migration, Initial Seed & Admin Bootstrap

Execute once against the Supabase connection URLs (outside `APP_ENV=production` local machine or in Render Shell):

```powershell
Set-Location backend
$env:APP_ENV="production"
$env:DATABASE_URL="postgresql+psycopg://vael_app_runtime:<RUNTIME_PASSWORD>@aws-0-<region>.pooler.supabase.com:6543/postgres"
$env:MIGRATION_DATABASE_URL="postgresql+psycopg://postgres:<OWNER_PASSWORD>@db.<project-ref>.supabase.co:5432/postgres"
$env:DATABASE_SSL_MODE="require"
$env:DISABLE_PREPARED_STATEMENTS="true"

# 1. Apply schema cleanly without create_all
.\.venv\Scripts\alembic.exe upgrade head

# 2. Seed initial 6 categories, 5 collections, 38 sarees, variants, coupons & CMS defaults (idempotent)
.\.venv\Scripts\python.exe -m app.scripts.seed_catalog

# 3. Bootstrap first SUPER_ADMIN interactively
.\.venv\Scripts\python.exe -m app.scripts.create_admin
```

Keep `AUTO_SEED_CATALOG=false` in Render (`render.yaml`) so application startups never mutate catalogue rows.

## 4. Backup, Data Migration & Rollback Plan

Before importing existing data from local PostgreSQL into Supabase:

1. **Pre-migration Supabase snapshot**:
   ```powershell
   pg_dump "$env:MIGRATION_DATABASE_URL" --format=custom --no-owner --no-privileges -f vael_supabase_pre_import.dump
   ```
2. **Export local PostgreSQL data cleanly (data-only after `alembic upgrade head`)**:
   ```powershell
   pg_dump "postgresql://postgres:postgres@localhost:5432/vael_ecommerce" --data-only --no-owner --column-inserts --exclude-table=alembic_version -f vael_local_data.sql
   ```
3. **Import into Supabase & validate FK integrity + counts**:
   Verify counts in Supabase match source counts (`categories=6`, `collections=5`, `products=38`, `orders`, `users`, `inventory`) with zero orphan foreign keys.
4. **Rollback**:
   ```powershell
   pg_restore --clean --if-exists --no-owner --no-privileges -d "$env:MIGRATION_DATABASE_URL" vael_supabase_pre_import.dump
   ```

## 5. Vercel Same-Origin Proxy & WebSocket Note

`vercel.json` rewrites `/api/:path*` to `https://<YOUR_RENDER_SERVICE>.onrender.com/api/:path*`, keeping HttpOnly session cookies (`SameSite=lax; Secure`) and CSRF validation on `https://demo-xr6t.vercel.app`. Standard Vercel edge HTTP rewrites do not proxy persistent WebSocket tunnels (`wss://`), so admin order notifications automatically retain their HTTP polling fallback (`GET /api/v1/admin/notifications`).
