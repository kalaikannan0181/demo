from __future__ import annotations

import logging
import re
import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.metrics import metrics
from app.core.rate_limit import (
    DEFAULT_POLICIES,
    RateLimitPolicy,
    classify_request_policy,
    extract_client_ip,
    rate_limiter,
    resolve_rate_subject,
)

logger = logging.getLogger("vael.gateway")

_SAFE_REQ_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{8,64}$")


class VaelGatewayMiddleware(BaseHTTPMiddleware):
    """Central API Gateway policy layer: Request-ID, payload limits, rate limiting, logging & metrics."""

    async def dispatch(self, request: Request, call_next):
        started = time.perf_counter()
        incoming_req_id = request.headers.get("X-Request-ID", "")
        request_id = incoming_req_id if _SAFE_REQ_ID_RE.match(incoming_req_id) else uuid.uuid4().hex
        request.state.request_id = request_id
        instance_id = settings.INSTANCE_ID or metrics.instance_id

        content_length_raw = request.headers.get("content-length")
        if content_length_raw and content_length_raw.isdigit():
            content_length = int(content_length_raw)
            is_upload = request.url.path.endswith("/media/upload")
            limit_bytes = settings.MAX_UPLOAD_BODY_BYTES if is_upload else settings.MAX_REQUEST_BODY_BYTES
            if content_length > limit_bytes:
                duration_ms = (time.perf_counter() - started) * 1000
                metrics.record_request(status_code=413, duration_ms=duration_ms)
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request payload exceeds configured gateway limit", "request_id": request_id},
                    headers={"X-Request-ID": request_id, "X-Backend-Instance": instance_id},
                )

        rl_headers: dict[str, str] = {}
        if settings.RATE_LIMIT_ENABLED:
            policy = classify_request_policy(request.method, request.url.path)
            if policy is not None:
                # For unauthenticated login flood protection per IP, use higher ceiling here while
                # /auth/login enforces tighter per-email+IP throttling so NAT peers are not locked out.
                effective_policy = (
                    RateLimitPolicy("auth_login_ip", limit=max(policy.limit * 4, 40), window_seconds=policy.window_seconds)
                    if policy.name == "auth_login"
                    else policy
                )
                subject = resolve_rate_subject(request)
                rl = rate_limiter.check(effective_policy, subject)
                rl_headers = {
                    "X-RateLimit-Limit": str(rl.limit),
                    "X-RateLimit-Remaining": str(rl.remaining),
                    "X-RateLimit-Backend": rl.backend,
                }
                if not rl.allowed:
                    duration_ms = (time.perf_counter() - started) * 1000
                    metrics.record_request(status_code=429, duration_ms=duration_ms)
                    logger.warning(
                        "rate_limit_exceeded request_id=%s policy=%s subject=%s path=%s ip=%s",
                        request_id,
                        rl.policy_name,
                        subject,
                        request.url.path,
                        extract_client_ip(request),
                    )
                    return JSONResponse(
                        status_code=429,
                        content={
                            "detail": "Rate limit exceeded. Please wait before retrying.",
                            "policy": rl.policy_name,
                            "retry_after": rl.retry_after,
                            "request_id": request_id,
                        },
                        headers={
                            **rl_headers,
                            "Retry-After": str(rl.retry_after),
                            "X-Request-ID": request_id,
                            "X-Backend-Instance": instance_id,
                        },
                    )

        try:
            response = await call_next(request)
        except Exception:
            duration_ms = (time.perf_counter() - started) * 1000
            metrics.record_request(status_code=500, duration_ms=duration_ms)
            raise

        duration_ms = (time.perf_counter() - started) * 1000
        metrics.record_request(status_code=response.status_code, duration_ms=duration_ms)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Backend-Instance"] = instance_id
        response.headers["X-Response-Time-Ms"] = f"{duration_ms:.2f}"
        for k, v in rl_headers.items():
            response.headers[k] = v

        logger.info(
            "gateway_access request_id=%s instance=%s method=%s path=%s status=%s duration_ms=%.2f ip=%s",
            request_id,
            instance_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            extract_client_ip(request),
        )
        return response
