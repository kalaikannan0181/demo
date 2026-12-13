"""Lightweight async load-test runner against a staging base URL (no external binary required)."""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
import statistics
import time

import httpx


async def run_stage(base_url: str, concurrency: int, total_requests: int) -> None:
    sem = asyncio.Semaphore(concurrency)
    latencies_ms: list[float] = []
    statuses: Counter[int] = Counter()
    instances: Counter[str] = Counter()
    errors = 0

    async with httpx.AsyncClient(base_url=base_url, timeout=10.0) as client:
        paths = [
            "/api/v1/products?page=1&page_size=24",
            "/api/v1/categories",
            "/api/v1/products/paithani-saffron-magenta",
            "/api/v1/health/ready",
        ]

        async def worker(idx: int) -> None:
            nonlocal errors
            path = paths[idx % len(paths)]
            async with sem:
                t0 = time.perf_counter()
                try:
                    res = await client.get(path)
                    latencies_ms.append((time.perf_counter() - t0) * 1000)
                    statuses[res.status_code] += 1
                    inst = res.headers.get("X-Backend-Instance")
                    if inst:
                        instances[inst] += 1
                except Exception:
                    errors += 1

        started = time.perf_counter()
        await asyncio.gather(*(worker(i) for i in range(total_requests)))
        wall = max(0.001, time.perf_counter() - started)

    sorted_l = sorted(latencies_ms)
    def pct(p: float) -> float:
        if not sorted_l:
            return 0.0
        return round(sorted_l[min(len(sorted_l) - 1, int(round((p / 100.0) * (len(sorted_l) - 1))))], 2)

    print(f"=== Concurrency={concurrency} | Requests={total_requests} | Wall={wall:.2f}s ===")
    print(f"RPS: {total_requests / wall:.2f} | Errors: {errors} | Statuses: {dict(statuses)}")
    if sorted_l:
        print(
            f"Avg: {statistics.mean(sorted_l):.2f}ms | P50: {pct(50)}ms | P95: {pct(95)}ms | P99: {pct(99)}ms"
        )
    if instances:
        print(f"Backend instance distribution: {dict(instances)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="VAEL staging load test runner")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--requests", type=int, default=100)
    args = parser.parse_args()
    asyncio.run(run_stage(args.base_url, args.concurrency, args.requests))


if __name__ == "__main__":
    main()
