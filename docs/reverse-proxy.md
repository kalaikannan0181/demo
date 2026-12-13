# Reverse Proxy Architecture

## What It Does

Terminates client traffic at a single origin (`Nginx` in Docker/staging, `Vercel Edge + Ingress` in production/K8s) and routes static storefront assets, SPA routes, REST APIs, and WebSockets to their respective upstreams without exposing database/Redis ports.

## Route Map

| Path Prefix | Upstream | Notes |
|---|---|---|
| `/`, `/products/*`, `/account/*`, `/admin/*` | React Vite SPA (`frontend:8080` or Vercel CDN) | SPA fallback excludes `/api/`, `/images/`, `/videos/`, `/assets/`, `/uploads/` |
| `/images/*`, `/videos/*` | Static CDN / `frontend:8080` | 30-day cache headers, root-relative asset URLs preserved |
| `/api/v1/admin/products/*/media/upload` | `vael_backend` (`8000`) | `client_max_body_size 85m` for product videos & images |
| `/api/v1/ws/` | `vael_backend` (`8000`) | `Upgrade` + `Connection "upgrade"`, `proxy_read_timeout 3600s` |
| `/api/*` | `vael_backend` (`8000`) | `2m` payload limit, forwarded `Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto` |

## Implemented Files

- Staging Nginx proxy: `nginx/nginx.conf`, `nginx/frontend.conf`
- Production Vercel same-origin API rewrite: `vercel.json` (`/api/:path*` -> `https://vael-fashion-api.onrender.com/api/:path*`)
- Kubernetes Ingress: `k8s/ingress.yaml`

> [!NOTE]
> Vercel rewrites handle REST `/api/v1/*` cleanly on same-origin HTTPS, whereas full duplex `wss://` WebSockets require connecting directly to the Render backend WebSocket URL (or Nginx/Ingress in Docker/K8s), with frontend polling fallback active.
