# Rate Limiting

## What It Does

Protects authentication, catalog, cart, payment, and admin mutation endpoints against brute-force attacks, scraping, and traffic spikes using Redis-backed **Sliding Window** and **Token Bucket** limiters (`HTTP 429` + `Retry-After`).

## Architecture & Implemented Files

- `backend/app/core/rate_limit.py`: `DistributedRateLimiter`, `RateLimitPolicy`, `extract_client_ip`, `resolve_rate_subject`, `classify_request_policy`.
- `backend/app/core/middleware.py`: `VaelGatewayMiddleware` enforces policies globally before route execution and returns `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Backend`, and `Retry-After`.
- `backend/app/api/v1/endpoints/auth.py`: Per-`email + IP` brute-force login throttle (`10/60s`) so one user on shared corporate/carrier NAT never locks out unrelated customers.
- `backend/app/api/v1/endpoints/admin_ops.py`: `PUT /api/v1/admin/rate-limits/{policy_name}` for Super Admin runtime threshold tuning.

## Configured Policies

| Policy | Limit / Window | Algorithm | Target Routes |
|---|---|---|---|
| `auth_login` | 10 / 60s (per email+IP), 40 / 60s IP ceiling | Sliding Window | `POST /api/v1/auth/login` |
| `auth_register` | 6 / 300s | Sliding Window | `POST /api/v1/auth/register` |
| `auth_recovery` | 5 / 300s | Sliding Window | `POST /api/v1/auth/forgot-password`, `/reset-password` |
| `catalog_read` | 180 / 60s | Token Bucket | `GET /api/v1/products*`, `/categories*`, `/collections*` |
| `coupon_validate` | 30 / 60s | Sliding Window | `POST /api/v1/coupons/validate` |
| `cart_write` | 60 / 60s | Token Bucket | `/api/v1/cart*` |
| `payments_write` | 20 / 60s | Sliding Window | `/api/v1/checkout*`, `/payments*`, `/pay/*`, `/refund-request` |
| `admin_write` | 90 / 60s | Token Bucket | Mutating `/api/v1/admin/*` |

## Security Considerations

- `extract_client_ip` only strips `X-Forwarded-For` when `request.client.host` is inside `TRUSTED_PROXIES`. Direct untrusted clients cannot spoof forwarded headers.
- `/api/v1/payments/razorpay/webhook` is exempt from general shopper rate limiting and protected instead by HMAC signature verification, payload size bounds, and `payment_webhook_events` deduplication.

## How To Test

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest tests/test_devops_resilience.py -k rate_limiting -v
```

## Expected Output & Common Failures

Returns `429` with `Retry-After` on the 4th failed login for the same email while allowing another user from the same IP. If Redis goes down, `DistributedRateLimiter` logs a warning and falls back to thread-safe in-memory windows.
