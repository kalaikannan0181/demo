# Load Balancing & Stateless Scaling

## What It Does

Distributes HTTP and WebSocket traffic evenly across multiple identical FastAPI backend instances (`backend-1`, `backend-2`, `backend-3`) backed by shared PostgreSQL and Redis.

## Architecture

- Nginx `least_conn` upstream (`nginx/nginx.conf`) with `max_fails=3 fail_timeout=15s` passive health checks across 3 FastAPI containers (`docker-compose.yml`), or Kubernetes `ClusterIP` Service (`k8s/backend.yaml`) across HPA-managed replicas (`2`–`6` pods).
- Backend statelessness:
  - Sessions, refresh tokens, carts, and orders live in PostgreSQL (`auth_sessions`, `carts`, `orders`).
  - Rate limits and catalog cache versions share state via Redis.
  - Real-time order notifications publish over Redis channel `vael:ws:orders` (`backend/app/websocket/orders.py`), so every connected customer/admin browser receives updates regardless of which FastAPI worker processed checkout.

## Health Probes

- `GET /api/v1/health/live` — lightweight liveness probe returning `instance_id`
- `GET /api/v1/health/ready` — verifies PostgreSQL `SELECT 1` and reports Redis status
- Response header `X-Backend-Instance` identifies the serving container/worker for verification.

## How To Test (Staging)

```powershell
python scripts/load_test.py --base-url http://localhost:8080 --concurrency 50 --requests 200
```
