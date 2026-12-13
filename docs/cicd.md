# CI/CD Pipeline

## What It Does

Automates validation, security scanning, and gated delivery across `.github/workflows/`:

1. `.github/workflows/ci-frontend.yml` — Runs on PRs & pushes to `main`: `pnpm install --frozen-lockfile`, `pnpm exec tsc --noEmit`, `pnpm build`, and verifies `dist/images` (>=48 JPG) & `dist/videos` (>=6 MP4).
2. `.github/workflows/ci-backend.yml` — Spins up live PostgreSQL 16 and Redis 7 containers, checks Python syntax (`compileall`), executes `alembic upgrade head`, runs `pytest -q`, and smoke-tests real Postgres seeding + Redis cache/rate-limiter integration.
3. `.github/workflows/security-and-containers.yml` — Checks no `.env` files are tracked in Git, builds `backend/Dockerfile` and `Dockerfile.frontend`, and runs Trivy filesystem vulnerability & secret scans.
4. `.github/workflows/cd-production.yml` — **Continuous Delivery** workflow (`workflow_dispatch` gated by CI pass + `production` GitHub environment approval) calling Render deploy hook & Vercel CLI when configured, then verifying production health.

## Continuous Delivery vs. Continuous Deployment

VAEL intentionally implements **Continuous Delivery** for production releases: every PR/push automatically executes full CI tests, while production rollout requires passing CI gates + manual environment approval before database migrations and deployment proceed.

## Rollback Procedure

1. Roll back Vercel deployment to previous immutable build from Vercel Dashboard or CLI.
2. Restore previous Render release image and run `alembic downgrade -1` only if a schema migration must be reverted cleanly (avoid destructive drop migrations in forward releases).
