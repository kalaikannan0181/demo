# Central API Gateway Policy Layer

## What It Does

Instead of splitting VAEL's ACID e-commerce domain into unnecessary microservices, VAEL combines Nginx ingress routing with `VaelGatewayMiddleware` (`backend/app/core/middleware.py`) inside `backend/app/main.py` to centralize cross-cutting gateway controls while keeping RBAC/ownership checks in FastAPI dependencies.

## Gateway Responsibilities

- Request correlation via `X-Request-ID` generation/validation.
- Request payload size bounds (`MAX_REQUEST_BODY_BYTES=2MB`, `MAX_UPLOAD_BODY_BYTES=85MB`) returning `413 Payload Too Large`.
- Distributed rate limiting (Redis Sliding Window & Token Bucket) returning `429` + `Retry-After`.
- CORS policy enforced outermost via `CORSMiddleware`.
- Structured access logs & latency histograms (`X-Response-Time-Ms`, P50/P95/P99 metrics).
- Authoritative route grouping under `/api/v1/*` (`/auth/*`, `/account/*`, `/products/*`, `/cart/*`, `/checkout/*`, `/orders/*`, `/payments/*`, `/admin/*`).
