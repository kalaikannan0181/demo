# Redis Product & Catalog Caching

## What It Does

Reduces PostgreSQL read load and improves storefront latency using a **cache-aside** pattern in Redis (`vael:products:list:*`, `vael:products:{slug}`, `vael:categories`, `vael:collections`, `vael:homepage`) with atomic version-based invalidation.

## Why VAEL Needs It & Safety Boundaries

Saree catalog, category, collection, and homepage sections are read heavily and updated infrequently by admins. **Never cached:** customer profiles, sessions, checkout totals, authoritative stock validation (`with_for_update()`), payments, or refunds.

## Implemented Files & Configuration

- `backend/app/core/cache.py`: `CatalogCache` with Redis `GET`/`SETEX`/`INCR vael:catalog:version` and automatic in-process fallback when `REDIS_URL` is unset or Redis disconnects.
- `backend/app/api/v1/endpoints/catalog.py`: Cache-aside wrappers on `/categories`, `/collections`, `/products/featured`, `/products/new-arrivals`, `/products/best-sellers`, `/products`, and `/products/{slug}`.
- `backend/app/api/v1/endpoints/admin_ops.py`: Caches `GET /api/v1/homepage` (`vael:homepage`) and invalidates via `catalog_cache.invalidate_catalog()` on CMS edits/deletions.
- `backend/app/api/v1/endpoints/admin.py`: Every product, price, media, category, collection, or inventory update calls `catalog_cache.invalidate_catalog()`, incrementing `vael:catalog:version` across all FastAPI instances so stale prices are never served.

Config in `backend/app/core/config.py`:
- `REDIS_URL`
- `CACHE_CATALOG_TTL_SECONDS` (default `300`)
- `CACHE_PRODUCT_TTL_SECONDS` (default `120`)

## How To Test

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest tests/test_devops_resilience.py -k cache -v
```
