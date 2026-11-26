# Shopfront: Full-Stack E-Commerce Application

A product catalogue with user accounts, per-user persistent shopping carts, database migrations, structured logging, and a Prometheus and Grafana monitoring stack. It runs on a single computer.

## Tech stack

- **Frontend:** HTML, CSS, vanilla JavaScript
- **Backend:** Python, FastAPI, Uvicorn
- **Database:** SQLite, with Alembic migrations
- **Auth:** bcrypt password hashing, signed JWT in an HttpOnly cookie
- **Monitoring:** `prometheus-client`, Prometheus, Grafana (Docker Compose)

## Prerequisites

- Python 3.9+, pip, Git
- Docker Desktop (only for the monitoring stack)

## Setup

Run from the repository root.

```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

alembic upgrade head              # create or upgrade the database schema
python db.py                      # load sample products (only if the table is empty)
uvicorn main:app --reload --host 0.0.0.0
```

To enable the failure-demo endpoints, set `ENABLE_DEBUG_ENDPOINTS=1` before starting Uvicorn (PowerShell: `$env:ENABLE_DEBUG_ENDPOINTS="1"`).

In a second terminal, from the repository root, start monitoring:

```bash
docker compose up -d
```

| URL | Purpose |
|---|---|
| http://localhost:8000 | Website |
| http://localhost:8000/docs | API documentation |
| http://localhost:8000/metrics | Prometheus metrics |
| http://localhost:9090/targets | Prometheus (`shop-backend` should be UP) |
| http://localhost:3000 | Grafana (user `admin`, password `admin`), dashboard "Shopfront monitoring" |

Stop monitoring with `docker compose down`.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | `dev-only-change-me` | Signs session tokens. Set a random value outside local development. |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `ENABLE_DEBUG_ENDPOINTS` | unset | Set to `1` to enable `/api/debug/*` |

## Database migrations

Migrations are in `backend/migrations/versions/` and are applied with `alembic upgrade head` from inside `backend/`.

- `0001_baseline`: Part 1 tables (`IF NOT EXISTS`, so an existing Part 1 database is unchanged)
- `0002_users_carts`: adds `products.stock` (default 20, existing products are preserved) and the `users`, `carts` and `cart_items` tables

To verify that products are preserved, compare `SELECT COUNT(*) FROM products` before and after upgrading.

## Architecture

```
Browser (HTML/JS) --HTTP + session cookie--> FastAPI (middleware, routers) --SQL--> SQLite
                                                   |            |
                                              /metrics     JSON logs (backend/logs/app.log)
                                                   v
                                  Prometheus (scrapes every 5s) --> Grafana
```

- The frontend only calls `/api/...` and never accesses the database.
- One FastAPI process serves the API, the static frontend and the product images.
- A middleware assigns a request ID, records metrics and writes one structured log line per request.

## API endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/products` | List products (`q`, `category`, `min_price`, `max_price`) |
| GET | `/api/products/{id}` | Product details |
| GET | `/api/categories` | Category names |
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/login` | Log in |
| POST | `/api/auth/logout` | Log out |
| GET | `/api/auth/me` | Current user |
| GET | `/api/cart` | View own cart and total (login required) |
| POST | `/api/cart/items` | Add a product (login required) |
| PUT | `/api/cart/items/{item_id}` | Change quantity (login required) |
| DELETE | `/api/cart/items/{item_id}` | Remove item (login required) |
| GET | `/metrics` | Prometheus metrics |
| GET | `/api/debug/error`, `/db-error`, `/slow` | Failure demo (only with `ENABLE_DEBUG_ENDPOINTS=1`) |

Status codes: 200/201 success, 400 invalid parameter combination, 401 not authenticated, 404 not found (including another user's cart item), 409 duplicate email or quantity above stock, 422 validation error, 500 server error.

## Authentication and authorization

- Passwords are hashed with bcrypt and never stored or logged in plain text.
- Sessions use a signed JWT (8-hour expiry) in an `HttpOnly`, `SameSite=Lax` cookie.
- No endpoint accepts a user ID from the client. The user comes from the session, and every cart query is scoped to that user, so another user's cart items return 404.
- Prices always come from the `products` table, never from the request. Stock is validated on the backend.

Authorization demo (Git Bash, macOS or Linux):

```bash
curl -c a.txt -X POST localhost:8000/api/auth/register -H "Content-Type: application/json" -d '{"email":"a@test.com","password":"password123"}'
curl -b a.txt -X POST localhost:8000/api/cart/items -H "Content-Type: application/json" -d '{"product_id":1,"quantity":2}'
curl -c b.txt -X POST localhost:8000/api/auth/register -H "Content-Type: application/json" -d '{"email":"b@test.com","password":"password123"}'
curl -i -b b.txt -X PUT localhost:8000/api/cart/items/1 -H "Content-Type: application/json" -d '{"quantity":99}'   # 404
curl -i localhost:8000/api/cart                                                                                  # 401
```

## Logging

Structured JSON logs (timestamp, level, logger, message, `request_id`) go to the console and `backend/logs/app.log`. They record API requests, failed logins, database errors and unhandled exceptions. Passwords, tokens, cookies and request bodies are never logged, and emails appear only as a short hash. The request ID is also returned in the `X-Request-ID` response header.

## Metrics and dashboard

Metrics: total requests, error counts, latency histogram, requests by endpoint and status, unhandled exceptions, database errors, login and session events, and the application metrics `cart_operations_total` and `cart_items_added_total`.

The provisioned Grafana dashboard shows request volume, latency percentiles, HTTP errors by status code, cart operations, failed logins, database errors and unhandled exceptions.

Demo (from `backend/`):

```bash
python traffic.py 60                         # generates mixed traffic, the dashboard updates within seconds
```

```powershell
# controlled failures (needs ENABLE_DEBUG_ENDPOINTS=1)
1..10 | % { curl.exe -s -o NUL http://localhost:8000/api/debug/error }
1..10 | % { curl.exe -s -o NUL http://localhost:8000/api/debug/db-error }
1..5  | % { curl.exe -s -o NUL "http://localhost:8000/api/debug/slow?seconds=2" }
```

These raise the 5xx, unhandled-exception and database-error panels and the p95/p99 latency. The matching log entries:

```powershell
Select-String '"level": "ERROR"' logs\app.log
```

To change a product's stock for testing: `python set_stock.py "Denim Jacket" 0`.

## Screenshots

Screenshots of the product pages, authentication flow, shopping cart, migration check, authorization demo, Prometheus targets, Grafana dashboard and logs are in the `screenshots/` folder.

## Implementation decisions

- Parts 2 and 3 extend the Part 1 code with new modules and small edits. The original endpoints are unchanged.
- Alembic owns the schema, and `db.py` only seeds an empty catalogue, so it cannot wipe user or cart data.
- Cookie sessions are used instead of `localStorage` tokens, so JavaScript cannot read the session.
- Metric labels use route templates (`/api/products/{product_id}`) to avoid creating a series per product ID.
- Cart metrics are recorded after the database commit, so only completed operations are counted.
- Run a single Uvicorn worker, because `prometheus-client` keeps counters in memory.

## Troubleshooting

| Problem | Fix |
|---|---|
| `no such table: users` | Run `alembic upgrade head` from inside `backend/` |
| `/metrics` or debug routes return 404 | An old Uvicorn may hold port 8000 (`netstat -ano \| findstr :8000`). Kill the extra process and restart once. For debug routes, set `ENABLE_DEBUG_ENDPOINTS=1` in the same terminal. |
| Prometheus target DOWN | Start Uvicorn with `--host 0.0.0.0` and make sure Docker is running |
| Grafana login fails | `docker compose exec grafana grafana cli admin reset-admin-password admin` |
| Dashboard shows "No data" | Check the Prometheus targets page, run `python traffic.py 60`, set the time range to the last 15 minutes |
