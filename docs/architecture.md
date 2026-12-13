# VAEL Fashion & Saree E-Commerce Architecture

## Overview

VAEL is built as a modular monolith REST/WebSocket API using **FastAPI + SQLAlchemy 2.x + PostgreSQL**, paired with a **React 19 + Vite + TypeScript + Tailwind CSS v4** storefront and dedicated Admin Management Portal. External persistence and traffic resilience use **Redis** (cache-aside, distributed rate limiting, WebSocket Pub/Sub fanout), **Cloudinary** (persistent media), **Razorpay** (Standard Checkout + HMAC webhooks), **Resend** (transactional emails), and **Shiprocket** (PIN serviceability & courier tracking).

## Why VAEL Uses This Architecture

A modular monolith gives transactional ACID guarantees across cart, inventory reservation (`inventory_reservations`), order creation, payment capture, and refunds without introducing distributed saga complexity prematurely, while horizontal FastAPI replicas share state through PostgreSQL and Redis.

## System Architecture Diagram

```mermaid
flowchart LR
    Client["Customer & Admin Browsers"] -->|"HTTPS / WSS"| Edge["Vercel Edge / Nginx Reverse Proxy"]
    Edge -->|"Static /, /images/*, /videos/*"| SPA["React 19 Vite Bundle"]
    Edge -->|"/api/v1/* & /api/v1/ws/orders"| GW["VaelGatewayMiddleware (Request-ID, Size Limit, Rate Limit)"]
    GW --> API1["FastAPI Instance 1"]
    GW --> API2["FastAPI Instance 2"]
    GW --> API3["FastAPI Instance 3"]
    API1 --> PG[("PostgreSQL 16/18")]
    API2 --> PG
    API3 --> PG
    API1 --> RD[("Redis 7 (Cache, RL, WS PubSub)")]
    API2 --> RD
    API3 --> RD
    API1 -->|"Circuit Breakers"| EXT["Razorpay · Cloudinary · Resend · Shiprocket · Google Maps"]
```

## Implemented Files

- Backend Entry & Gateway: `backend/app/main.py`, `backend/app/core/middleware.py`
- Config & Resilience: `backend/app/core/config.py`, `backend/app/core/cache.py`, `backend/app/core/rate_limit.py`, `backend/app/core/circuit_breaker.py`, `backend/app/core/metrics.py`
- Stateless WebSockets: `backend/app/websocket/orders.py`
- Frontend SPA & Razorpay Checkout: `src/App.tsx`, `src/api/client.ts`, `src/api/razorpay.ts`
- Staging & Production Infrastructure: `vercel.json`, `render.yaml`, `docker-compose.yml`, `nginx/nginx.conf`, `k8s/*.yaml`, `.github/workflows/*.yml`
