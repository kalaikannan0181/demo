# Service Discovery

## What It Does

Eliminates hardcoded IP addresses across VAEL environments by relying on runtime-native DNS service discovery (Docker Compose bridge DNS and Kubernetes CoreDNS), with automatic client reconnection handling if a dependency container restarts.

## Discovery Mapping

| Environment | PostgreSQL Endpoint | Redis Endpoint | Backend Upstream |
|---|---|---|---|
| Local Dev | `localhost:5432` | `127.0.0.1:6379` (optional) | `127.0.0.1:8000` |
| Docker Compose Staging | `postgres:5432` | `redis://redis:6379/0` | `backend-1:8000`, `backend-2:8000`, `backend-3:8000` |
| Kubernetes Staging | `postgres.vael-staging.svc.cluster.local:5432` | `redis://redis.vael-staging.svc.cluster.local:6379/0` | `vael-backend.vael-staging.svc.cluster.local:8000` |

## Why Consul Was Not Added

Docker Compose DNS and Kubernetes `ClusterIP` Services natively register, health-check, and load-balance VAEL's services without introducing another stateful quorum component.

## Reconnection Behaviour

- PostgreSQL uses SQLAlchemy `pool_pre_ping=True` (`backend/app/database/session.py`).
- Redis uses `health_check_interval=15` and automatic `reset_redis_client()` backoff (`backend/app/core/redis_client.py`), while WebSocket Pub/Sub automatically reconnects in a supervised loop (`backend/app/websocket/orders.py`).
