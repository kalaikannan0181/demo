# VAEL End-to-End & DevOps Testing Report

## 1. Executed Test Suites & Results

### Backend Unit & Integration Tests (`pytest`)
Command:
```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q
```
Result: **22 passed, 1 warning in 17.57s** (`test_admin_bootstrap.py`, `test_admin_panel.py`, `test_application.py`, `test_auth.py`, `test_commerce.py`, `test_devops_resilience.py`).

Coverage verified:
- Registration, duplicate account prevention, CSRF, cookie session & refresh-token rotation, password reset one-time tokens.
- Super Admin bootstrap CLI, RBAC isolation, product/price/variant/media management & catalog cache invalidation.
- Server-side cart/checkout pricing, GST, coupons, idempotency, Razorpay signature + gateway entity verification, fail-closed webhooks without `RAZORPAY_WEBHOOK_SECRET`, unconfigured Shiprocket serviceability (`verified: false`, `source: manual_unverified`).
- Concurrency-safe `inventory_reservations`: failed payment single release, double-release/cancel idempotency, 15-minute reservation auto-expiration on concurrent shopping/checkout.
- Rate limiting (`429` + `Retry-After`), shared corporate IP isolation (`alice` vs `bob`), spoofed `X-Forwarded-For` rejection, Redis-double cache hit/miss & zero DB queries on cache hit, 3-state circuit breaker recovery, gateway payload size rejection (`413`), and admin-gated JSON & Prometheus metrics.

### Database Migration Verification (`alembic`)
Command:
```powershell
Set-Location backend
.\.venv\Scripts\alembic.exe upgrade head
```
Result: `Running upgrade 0004 -> 0005, Add inventory_reservations table for concurrency-safe stock lifecycle` succeeded against local PostgreSQL 18 (`vael_ecommerce`).

### Frontend TypeScript & Production Build
Commands:
```powershell
pnpm exec tsc --noEmit
pnpm build
```
Result: TypeScript check exited `0`; `vite build` transformed `2840` modules in `4.14s` cleanly (`dist/index.html`, `dist/assets/*`, 48 `dist/images/*.jpg`, 6 `dist/videos/*.mp4`).

## 2. Live PostgreSQL Server Benchmarks

### Cache Miss vs. Cache Hit (`GET /api/v1/products/kanjeevaram-crimson-bridal`)
- Cold request (Cache Miss against PostgreSQL 18): `200`, server time `X-Response-Time-Ms: 62.01`
- Second request (Cache Hit): `200`, server time `X-Response-Time-Ms: 2.87`
- Third request (Cache Hit): `200`, server time `X-Response-Time-Ms: 3.48`

### Controlled Load Test (`scripts/load_test.py` against `http://127.0.0.1:8000`)
- **10 concurrent / 30 requests**: `Wall=0.87s`, `RPS=34.66`, `Errors=0`, `Avg=228.59ms`, `P50=135.61ms`, `P95=549.67ms`, `P99=599.85ms`
- **50 concurrent / 60 requests**: `Wall=1.10s`, `RPS=54.42`, `Errors=0`, `Avg=695.82ms`, `P50=781.53ms`, `P95=862.61ms`, `P99=873.27ms`
- **100 concurrent / 80 requests**: `Wall=1.51s`, `RPS=52.94`, `Errors=0`, `Avg=1125.44ms`, `P50=1114.18ms`, `P95=1307.85ms`, `P99=1342.85ms`

### Vite Dev Proxy & Health Probes (`http://127.0.0.1:8443`)
- `GET /api/v1/health/live` -> `200` (`status: "alive"`, `instance_id: "vael-local-8000"`, `X-Request-ID`, `X-Backend-Instance`)
- `GET /api/v1/health/ready` -> `200` (`status: "ready"`, `database: "connected"`)

## 3. Environment Boundaries & Unverified Local Daemons

`docker`, `kubectl`, `kind`, `nginx`, and `redis-server` CLIs are not installed in this local Windows environment. Therefore live multi-container `docker compose up`, live `nginx` load-balancer failover, live Redis cluster Pub/Sub across separate OS containers, and local `kind` Kubernetes pod scheduling remain pending execution on a Docker/Kubernetes-enabled host or GitHub Actions runner.
