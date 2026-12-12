# VAEL Fashion Commerce

VAEL is a premium React/Vite fashion storefront with a separately deployable FastAPI commerce API.
The frontend experience is established; backend development is being delivered in phases so payment,
inventory, and customer workflows are never represented as complete before they are verified.

## Current implementation

- Premium responsive storefront with nine interactive homepage experiences
- Routed product catalogue and product detail presentation
- FastAPI application with PostgreSQL/SQLAlchemy configuration
- Initial relational commerce schema and Alembic migration
- Read-only category and product APIs with search, filters, sorting, stock visibility, and pagination

Phase 5 authentication is now implemented, including Argon2 password hashes, rotating refresh
sessions, HttpOnly cookies, CSRF validation, one-time password resets, customer profiles, addresses,
and server-side customer/admin role enforcement.

Server-backed cart/checkout, Razorpay, full admin operations, and third-party commerce integrations
remain subsequent phases.

## Frontend

Requirements: Node.js and pnpm versions from `.mise.toml`.

```bash
pnpm install
cp .env.example .env.local
pnpm build
```

Start the frontend development server with `pnpm dev`.

## Backend

Requirements: Python 3.12+ and PostgreSQL 15+.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set DATABASE_URL and generate a strong SECRET_KEY in .env.
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Generate a signing secret without printing it into source code:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Create or promote an administrator interactively after migrations:

```bash
cd backend
python -m scripts.create_admin
```

API documentation is available at `http://localhost:8000/docs` outside production.

Run backend tests:

```bash
cd backend
source .venv/bin/activate
pytest -q
```

Validate the frontend:

```bash
pnpm format
pnpm exec tsc --noEmit
pnpm build
```

## Implemented APIs

- `GET /api/v1/health`
- `GET /api/v1/categories`
- `GET /api/v1/products`
- `GET /api/v1/products/{slug}`
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `GET/PATCH /api/v1/auth/me`
- `POST /api/v1/auth/change-password`
- `POST /api/v1/auth/forgot-password`
- `POST /api/v1/auth/reset-password`
- `GET/POST /api/v1/auth/addresses`
- `PUT/DELETE /api/v1/auth/addresses/{address_id}`
- `GET /api/v1/admin/session`

Product list query parameters include `search`, `category`, `size`, `colour`, `in_stock`,
`minimum_price`, `maximum_price`, `sort`, `page`, and `page_size`.

## Environment and security

Never commit `.env` files or credentials. Browser code receives only `VITE_API_BASE_URL`.
Database, JWT, Razorpay, Cloudinary, Resend, Shiprocket, Google Maps server, and Redis secrets belong
only in the backend environment. Razorpay live mode must not be enabled before test-mode signature and
webhook verification is complete.
