# Circuit Breaker Pattern

## What It Does

Prevents cascading timeouts and thread exhaustion when external SaaS dependencies (**Razorpay**, **Shiprocket**, **Resend**, **Google Maps**, **Cloudinary**) degrade or go offline.

## State Machine

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failures >= CIRCUIT_FAILURE_THRESHOLD (5)
    OPEN --> HALF_OPEN: recovery timeout elapsed (30s)
    HALF_OPEN --> CLOSED: trial request succeeds
    HALF_OPEN --> OPEN: trial request fails
```

## Implemented Files & Payment Safety

- `backend/app/core/circuit_breaker.py`: Thread-safe `CircuitBreaker` & `CircuitRegistry` (`circuits`).
- `backend/app/integrations/razorpay.py`, `shiprocket.py`, `resend.py`, `google_maps.py`, `cloudinary.py`: Wrap outbound `httpx` requests through `circuits.get("<service>").call(...)`.
- `backend/app/api/v1/endpoints/payments.py`: Reuses stored `payment.provider_order_id` on `POST /payments/razorpay/create-order` so timed-out retries do not create duplicate Razorpay orders, and keeps payment status `"pending"` whenever Razorpay is unreachable or the circuit is `OPEN` (`503`).

## How To Test

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest tests/test_devops_resilience.py -k circuit_breaker -v
```
