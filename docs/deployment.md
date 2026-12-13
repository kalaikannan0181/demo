# Deployment Guide

## Production Architecture (Vercel + Render + Managed PostgreSQL)

1. **Frontend (Vercel)**: Connected to `https://github.com/kalaikannan0181/demo` (`main` branch).
   - Build command: `pnpm build`, Output: `dist` (`publicDir: public` copies all 48 `.jpg` images and 6 `.mp4` videos cleanly).
   - `vercel.json` proxies `/api/:path*` to Render (`https://vael-fashion-api.onrender.com/api/:path*`) while preserving static `/images/*`, `/videos/*`, `/assets/*`, and SPA routes.
2. **Backend & PostgreSQL (Render)**: Defined in `render.yaml`.
   - Service root: `backend`
   - `preDeployCommand: alembic upgrade head`
   - `startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - `healthCheckPath: /api/v1/health`
   - Managed PostgreSQL database `vael-postgres` (`Settings._normalize_database_url` converts `postgres://` and `postgresql://` to `postgresql+psycopg://` automatically).

## Local Development PowerShell Commands

```powershell
# Backend Setup & Migration
Set-Location backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend Build & Dev Server (separate shell at project root)
pnpm install --frozen-lockfile
pnpm exec tsc --noEmit
pnpm build
pnpm dev
```

## Production Required Secrets (Render Environment)

Set on Render before switching `APP_ENV=production`: `SECRET_KEY` (>=32 chars), `DATABASE_URL`, `REDIS_URL`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`, `RESEND_API_KEY`, `EMAIL_FROM`, `FRONTEND_URL=https://demo-xr6t.vercel.app`, `CORS_ORIGINS=https://demo-xr6t.vercel.app`.
