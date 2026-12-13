from __future__ import annotations

from collections import deque
import os
import socket
import threading
import time
from typing import Any


class MetricsRegistry:
    """Thread-safe in-memory telemetry for requests, latency percentiles, DB queries, cache, and circuits."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.started_at = time.time()
        self.instance_id = f"{socket.gethostname()}-{os.getpid()}"
        self.total_requests = 0
        self.failed_requests = 0
        self.rate_limited_requests = 0
        self.status_counts: dict[str, int] = {}
        self.latencies_ms: deque[float] = deque(maxlen=2000)
        self.cache_hits = 0
        self.cache_misses = 0
        self.cache_errors = 0
        self.cache_latency_ms: deque[float] = deque(maxlen=500)
        self.db_queries_total = 0

    def record_request(self, *, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self.total_requests += 1
            if status_code >= 500:
                self.failed_requests += 1
            if status_code == 429:
                self.rate_limited_requests += 1
            bucket = f"{status_code // 100}xx"
            self.status_counts[bucket] = self.status_counts.get(bucket, 0) + 1
            self.latencies_ms.append(round(duration_ms, 3))

    def record_cache(self, *, hit: bool | None, duration_ms: float, error: bool = False) -> None:
        with self._lock:
            if error:
                self.cache_errors += 1
            elif hit is True:
                self.cache_hits += 1
            elif hit is False:
                self.cache_misses += 1
            self.cache_latency_ms.append(round(duration_ms, 3))

    def record_db_query(self) -> None:
        with self._lock:
            self.db_queries_total += 1

    @staticmethod
    def _percentile(sorted_vals: list[float], pct: float) -> float:
        if not sorted_vals:
            return 0.0
        idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
        return round(sorted_vals[idx], 3)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            elapsed = max(1.0, time.time() - self.started_at)
            lats = sorted(self.latencies_ms)
            cache_lats = list(self.cache_latency_ms)
            cache_total = self.cache_hits + self.cache_misses
            hit_ratio = round(self.cache_hits / cache_total, 4) if cache_total > 0 else 0.0
            return {
                "instance_id": self.instance_id,
                "uptime_seconds": round(elapsed, 1),
                "total_requests": self.total_requests,
                "requests_per_second": round(self.total_requests / elapsed, 3),
                "failed_requests": self.failed_requests,
                "rate_limited_requests": self.rate_limited_requests,
                "error_rate": round(self.failed_requests / self.total_requests, 4) if self.total_requests else 0.0,
                "status_counts": dict(self.status_counts),
                "avg_latency_ms": round(sum(lats) / len(lats), 3) if lats else 0.0,
                "p50_latency_ms": self._percentile(lats, 50),
                "p95_latency_ms": self._percentile(lats, 95),
                "p99_latency_ms": self._percentile(lats, 99),
                "db_queries_total": self.db_queries_total,
                "cache": {
                    "hits": self.cache_hits,
                    "misses": self.cache_misses,
                    "errors": self.cache_errors,
                    "hit_ratio": hit_ratio,
                    "avg_latency_ms": round(sum(cache_lats) / len(cache_lats), 3) if cache_lats else 0.0,
                },
            }

    def render_prometheus(self, circuit_states: dict[str, dict[str, Any]], redis_ok: bool, db_ok: bool) -> str:
        snap = self.snapshot()
        lines = [
            "# HELP vael_http_requests_total Total HTTP requests handled by this FastAPI instance",
            "# TYPE vael_http_requests_total counter",
            f'vael_http_requests_total{{instance="{snap["instance_id"]}"}} {snap["total_requests"]}',
            "# HELP vael_http_requests_failed_total Total 5xx HTTP responses",
            "# TYPE vael_http_requests_failed_total counter",
            f'vael_http_requests_failed_total{{instance="{snap["instance_id"]}"}} {snap["failed_requests"]}',
            "# HELP vael_http_rate_limited_total Total 429 rate-limited responses",
            "# TYPE vael_http_rate_limited_total counter",
            f'vael_http_rate_limited_total{{instance="{snap["instance_id"]}"}} {snap["rate_limited_requests"]}',
            "# HELP vael_http_latency_ms Request latency summary in milliseconds",
            "# TYPE vael_http_latency_ms gauge",
            f'vael_http_latency_ms{{quantile="0.50"}} {snap["p50_latency_ms"]}',
            f'vael_http_latency_ms{{quantile="0.95"}} {snap["p95_latency_ms"]}',
            f'vael_http_latency_ms{{quantile="0.99"}} {snap["p99_latency_ms"]}',
            "# HELP vael_cache_hits_total Catalog Redis/local cache hits",
            "# TYPE vael_cache_hits_total counter",
            f'vael_cache_hits_total {snap["cache"]["hits"]}',
            "# HELP vael_cache_misses_total Catalog Redis/local cache misses",
            "# TYPE vael_cache_misses_total counter",
            f'vael_cache_misses_total {snap["cache"]["misses"]}',
            "# HELP vael_db_queries_total SQLAlchemy database queries executed",
            "# TYPE vael_db_queries_total counter",
            f'vael_db_queries_total {snap["db_queries_total"]}',
            "# HELP vael_dependency_up Dependency connectivity (1=up, 0=down)",
            "# TYPE vael_dependency_up gauge",
            f'vael_dependency_up{{service="postgres"}} {1 if db_ok else 0}',
            f'vael_dependency_up{{service="redis"}} {1 if redis_ok else 0}',
            "# HELP vael_circuit_breaker_state Circuit breaker state (0=closed, 1=half_open, 2=open)",
            "# TYPE vael_circuit_breaker_state gauge",
        ]
        state_num = {"closed": 0, "half_open": 1, "open": 2}
        for name, info in circuit_states.items():
            lines.append(
                f'vael_circuit_breaker_state{{dependency="{name}"}} {state_num.get(info.get("state", "closed"), 0)}'
            )
        return "\n".join(lines) + "\n"


metrics = MetricsRegistry()
