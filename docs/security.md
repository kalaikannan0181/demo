# Security Architecture & Review

## Key Controls Implemented

- **Authentication & Passwords**: Argon2 password hashing (`pwdlib`), JWT access tokens stored in `HttpOnly` `SameSite=lax` cookies (`Secure=true` in production), refresh-token rotation (`auth_sessions`), one-time SHA-256 hashed password reset tokens.
- **CSRF & CORS**: Double-submit `vael_csrf` cookie matched against `X-CSRF-Token` header and session hash on mutating requests; explicit origin allow-list (`allowed_origins`).
- **Payment Integrity**: Mandatory HMAC signature validation + server-side `fetch_razorpay_payment` verification (order ID, currency `INR`, paise amount match, `captured`/`authorized` status) on both `/payments/razorpay/verify` and `/orders/{order_number}/pay/verify`. Razorpay webhook fails closed (`503`) if `RAZORPAY_WEBHOOK_SECRET` is unset and deduplicates events via `payment_webhook_events`.
- **Rate Limiting & Spoof Protection**: Sliding-window / token-bucket limits via Redis (`TRUSTED_PROXIES` validated before reading `X-Forwarded-For`).
- **Inventory ACID Locks**: `SELECT ... FOR UPDATE` row locking on `inventory` (`with_for_update()`) ordered by `variant_id` with `inventory_reservations` preventing overselling and double-release.
- **Upload & Container Hardening**: File size/MIME allowlists, `MAX_REQUEST_BODY_BYTES=2MB` gateway guard, non-root Docker UID `10001`, private Compose database network, Kubernetes `NetworkPolicy` isolating `postgres` and `redis`, `.gitignore` + CI secret guard blocking committed `.env` files.
