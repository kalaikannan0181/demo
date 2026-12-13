# Monitoring & Observability

## What It Does

Tracks real-time HTTP traffic, latencies, errors, rate-limit rejections, catalog cache hit/miss efficiency, SQL query counts, dependency health, and external integration circuit-breaker states without third-party SaaS lock-in.

## Implemented Endpoints & Files

- `backend/app/core/metrics.py`: Thread-safe `MetricsRegistry` (`total_requests`, `failed_requests`, `rate_limited_requests`, P50/P95/P99 latency percentiles, `db_queries_total` via SQLAlchemy `before_cursor_execute` listener, cache hits/misses/errors, Prometheus exposition formatter).
- `backend/app/api/v1/endpoints/admin_ops.py`:
  - `GET /api/v1/admin/metrics` (Admin JSON operational dashboard payload)
  - `GET /api/v1/admin/metrics/prometheus` (Admin-authenticated Prometheus text metrics)
- `backend/app/api/v1/endpoints/health.py`: `GET /api/v1/health/live`, `GET /api/v1/health/ready`, `GET /api/v1/health`.
- `monitoring/prometheus.yml`: Prometheus scrape config targeting `backend-1:8000`, `backend-2:8000`, `backend-3:8000`.

> [!IMPORTANT]
> Both `/api/v1/admin/metrics` and `/api/v1/admin/metrics/prometheus` enforce `AdminUser` role authorization so internal latencies, database status, and rate-limit counts are never leaked unauthenticated.
