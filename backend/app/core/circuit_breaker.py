from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable, Literal, TypeVar

from app.core.config import settings

logger = logging.getLogger(__name__)
T = TypeVar("T")

CircuitState = Literal["closed", "open", "half_open"]


class CircuitBreakerOpenError(RuntimeError):
    def __init__(self, service: str, retry_after_seconds: int) -> None:
        self.service = service
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"Circuit breaker OPEN for '{service}'. Retry in {retry_after_seconds}s."
        )


class CircuitBreaker:
    """Thread-safe three-state circuit breaker (CLOSED -> OPEN -> HALF_OPEN)."""

    def __init__(
        self,
        service: str,
        *,
        failure_threshold: int | None = None,
        recovery_seconds: int | None = None,
        half_open_max_calls: int | None = None,
    ) -> None:
        self.service = service
        self.failure_threshold = failure_threshold or settings.CIRCUIT_FAILURE_THRESHOLD
        self.recovery_seconds = recovery_seconds or settings.CIRCUIT_RECOVERY_SECONDS
        self.half_open_max_calls = half_open_max_calls or settings.CIRCUIT_HALF_OPEN_MAX_CALLS
        self._lock = threading.Lock()
        self._state: CircuitState = "closed"
        self._failure_count = 0
        self._opened_at: float | None = None
        self._half_open_inflight = 0
        self._total_successes = 0
        self._total_failures = 0
        self._total_short_circuits = 0

    def _current_state_locked(self) -> CircuitState:
        if self._state == "open" and self._opened_at is not None:
            if time.monotonic() - self._opened_at >= self.recovery_seconds:
                self._state = "half_open"
                self._half_open_inflight = 0
                logger.info("Circuit breaker [%s] transitioned OPEN -> HALF_OPEN", self.service)
        return self._state

    @property
    def state(self) -> CircuitState:
        with self._lock:
            return self._current_state_locked()

    def allow_request(self) -> None:
        with self._lock:
            current = self._current_state_locked()
            if current == "open":
                elapsed = time.monotonic() - (self._opened_at or time.monotonic())
                retry_after = max(1, int(self.recovery_seconds - elapsed) + 1)
                self._total_short_circuits += 1
                raise CircuitBreakerOpenError(self.service, retry_after)
            if current == "half_open":
                if self._half_open_inflight >= self.half_open_max_calls:
                    self._total_short_circuits += 1
                    raise CircuitBreakerOpenError(self.service, 2)
                self._half_open_inflight += 1

    def record_success(self) -> None:
        with self._lock:
            self._total_successes += 1
            was_half_open = self._state == "half_open"
            self._failure_count = 0
            self._opened_at = None
            self._half_open_inflight = 0
            if was_half_open or self._state == "open":
                self._state = "closed"
                logger.info("Circuit breaker [%s] recovered -> CLOSED", self.service)

    def record_failure(self, exc: BaseException | None = None) -> None:
        with self._lock:
            self._total_failures += 1
            current = self._current_state_locked()
            if current == "half_open":
                self._state = "open"
                self._opened_at = time.monotonic()
                self._half_open_inflight = 0
                logger.warning("Circuit breaker [%s] HALF_OPEN trial failed -> OPEN (%s)", self.service, exc)
                return

            self._failure_count += 1
            if self._failure_count >= self.failure_threshold:
                self._state = "open"
                self._opened_at = time.monotonic()
                logger.warning(
                    "Circuit breaker [%s] reached %s failures -> OPEN (%s)",
                    self.service,
                    self._failure_count,
                    exc,
                )

    def reset(self) -> None:
        with self._lock:
            self._state = "closed"
            self._failure_count = 0
            self._opened_at = None
            self._half_open_inflight = 0

    def call(
        self,
        fn: Callable[..., T],
        *args: Any,
        fallback: Callable[[], T] | None = None,
        **kwargs: Any,
    ) -> T:
        try:
            self.allow_request()
        except CircuitBreakerOpenError:
            if fallback is not None:
                return fallback()
            raise

        try:
            result = fn(*args, **kwargs)
        except Exception as exc:
            self.record_failure(exc)
            raise
        self.record_success()
        return result

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            current = self._current_state_locked()
            retry_after = 0
            if current == "open" and self._opened_at is not None:
                retry_after = max(1, int(self.recovery_seconds - (time.monotonic() - self._opened_at)) + 1)
            return {
                "service": self.service,
                "state": current,
                "failure_count": self._failure_count,
                "failure_threshold": self.failure_threshold,
                "recovery_seconds": self.recovery_seconds,
                "retry_after_seconds": retry_after,
                "total_successes": self._total_successes,
                "total_failures": self._total_failures,
                "total_short_circuits": self._total_short_circuits,
            }


class CircuitRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._breakers: dict[str, CircuitBreaker] = {
            name: CircuitBreaker(name)
            for name in ("razorpay", "shiprocket", "resend", "google_maps", "cloudinary")
        }

    def get(self, name: str) -> CircuitBreaker:
        with self._lock:
            if name not in self._breakers:
                self._breakers[name] = CircuitBreaker(name)
            return self._breakers[name]

    def all_snapshots(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {name: cb.snapshot() for name, cb in self._breakers.items()}

    def reset_all(self) -> None:
        with self._lock:
            for cb in self._breakers.values():
                cb.reset()


circuits = CircuitRegistry()
