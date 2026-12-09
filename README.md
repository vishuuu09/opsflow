# OpsFlow — Operations & Data Processing Platform

OpsFlow is a Python backend project that combines a REST API for customer, product, and order operations with a CSV data-processing pipeline. It demonstrates layered application design, database-backed CRUD workflows, validation, duplicate detection, data transformation, reporting, and automated tests.

## Technology stack

- Python 3.12
- FastAPI and Pydantic
- SQLAlchemy 2.x with SQLite
- Pandas for CSV/data processing
- Pytest and FastAPI TestClient
- GitHub Actions

## Project structure

```text
opsflow/
├── alembic/
│   └── versions/        # Versioned database migrations
├── alembic.ini          # Alembic configuration
├── app/
│   ├── api/             # Customer, product, order, and report endpoints
│   ├── core/            # Settings and database session management
│   ├── models/          # SQLAlchemy models
│   ├── repositories/    # Database access layer
│   ├── schemas/         # Pydantic request/response schemas
│   ├── services/        # Business logic
│   └── main.py          # FastAPI application
├── data/
│   └── sample.csv
├── processing/
│   ├── csv_reader.py
│   ├── duplicate_detector.py
│   ├── transformer.py
│   └── validator.py
├── scripts/
│   └── run_pipeline.py
├── tests/
│   ├── unit/
│   └── integration/
├── .github/workflows/ci.yml
├── .gitignore
└── requirements.txt
```

## Prerequisites

- Python 3.12+
- Git

## Run locally (Windows PowerShell)

```powershell
git clone https://github.com/vishuuu09/opsflow.git
cd opsflow

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt

uvicorn app.main:app --reload
```

Open the interactive API documentation at [http://127.0.0.1:8000/api/docs](http://127.0.0.1:8000/api/docs).

The default database URL is `sqlite:///./opsflow.db`. Set `DATABASE_URL` in the environment to use a different SQLAlchemy-supported database URL.

API requests are rate-limited to 120 requests per client per 60-second rolling window by default. Configure `RATE_LIMIT_REQUESTS` and `RATE_LIMIT_WINDOW_SECONDS` through environment variables. The included limiter is process-local; use a shared store such as Redis when deploying multiple workers or application instances.

## API overview

The API routers are mounted under the `/v1` prefix:

| Area | Endpoint examples |
|---|---|
| Customers | `/v1/customers/` |
| Products | `/v1/products/` |
| Orders | `/v1/orders/` |
| Reports | `/v1/reports/` |
| Health | `/health`, `/health/live`, `/health/ready` |

See the Swagger UI at `/api/docs` for the exact methods, request schemas, filters, and response models.

## Database migrations

OpsFlow uses Alembic to track database schema changes. The initial migration creates the customers, products, orders, and order-items tables, including their indexes and foreign keys.

Apply all pending migrations:

```powershell
alembic upgrade head
```

Create a migration after changing SQLAlchemy models:

```powershell
alembic revision --autogenerate -m "describe the schema change"
```

Review every generated migration before applying it. Autogeneration is a starting point, not a substitute for checking data-preserving upgrade and downgrade operations.

Other useful commands:

- `alembic current`: show the database's applied revision.
- `alembic history`: list available revisions.
- `alembic downgrade -1`: revert one revision.
- `alembic check`: detect schema differences between the database and SQLAlchemy metadata.

Set `DATABASE_URL` to select the target database. Back up production data before applying migrations. For an existing database whose schema was created outside Alembic, compare it with the initial migration before adopting migration tracking; do not blindly run the initial create-table migration against existing tables.

## Database pooling and transactions
Order creation locks selected inventory rows with `SELECT ... FOR UPDATE` on databases that support row-level locking, in ascending product ID order to reduce deadlock risk. It also decrements stock using conditional SQL updates (`stock_quantity >= requested_quantity`) rather than relying only on values read earlier. This protects the stock constraint even on SQLite, where row-level `FOR UPDATE` is not implemented. PostgreSQL remains the recommended production database for higher-concurrency workloads.


The SQLAlchemy engine uses connection pre-ping to detect stale pooled connections and configurable pool sizing for file-backed databases. In-memory SQLite uses a shared static connection pool for reliable test and local behavior.

Configure the pool with environment variables:

- `DB_POOL_SIZE`: persistent connections in the pool (default: `5`).
- `DB_MAX_OVERFLOW`: temporary connections above the pool size (default: `10`).
- `DB_POOL_TIMEOUT`: seconds to wait for a connection (default: `30`).
- `DB_POOL_RECYCLE`: connection recycle interval in seconds (default: `1800`; `-1` disables recycling).
- `DB_POOL_PRE_PING`: check a connection before using it (default: `true`).

The request-scoped database dependency rolls back the active transaction when an exception escapes a request and always closes the session. Successful write endpoints remain responsible for explicitly committing their changes.

## Authentication and role-based authorization

Business endpoints under `/v1/customers`, `/v1/products`, `/v1/orders`, and `/v1/reports` require a bearer access token. Obtain a token from `POST /v1/auth/token` using a JSON body containing `username` and `password`, then send it as `Authorization: Bearer <access_token>`. `GET /v1/auth/me` returns the authenticated account. Access tokens expire after 30 minutes by default; configure `ACCESS_TOKEN_EXPIRE_MINUTES` (5–1440).

OpsFlow supports three roles:

- `viewer`: read customers, products, orders, and reports.
- `operator`: viewer permissions plus create and update operations.
- `admin`: all operator permissions plus delete operations.

Public registration is intentionally disabled. After applying migrations, create the first account from the project root with `python scripts/create_user.py --username admin --role admin`. The script prompts for the password without echoing it. Create additional accounts with the `viewer` or `operator` role as needed.

Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes; plaintext passwords are never stored. JWTs are signed with `JWT_SECRET_KEY`. The built-in key is for local development only: before any deployment, set a unique cryptographically random secret of at least 32 characters in the environment and protect it like a password. Never commit production secrets. CORS restrictions and rate limiting are not substitutes for authentication or authorization.

The in-process rate limiter is suitable only for a single application process. Use a shared store such as Redis for multiple workers or instances. Deploy behind HTTPS, restrict database network access, store secrets outside source control, and establish tested backup and restore procedures before handling production data.

## API security

- CORS is restricted to the origins listed in `BACKEND_CORS_ORIGINS` (default: `http://localhost:3000`). Requests from other browser origins are not granted cross-origin access.
- The API allows only the required HTTP methods and headers; credentials are not enabled for cross-origin requests.
- Responses include `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy` headers.

Configure the allowed origins as a JSON array in your environment. For example, in Windows PowerShell:

```powershell
$env:BACKEND_CORS_ORIGINS = '["http://localhost:3000","https://your-frontend.example"]'
uvicorn app.main:app --reload
```

Use only trusted frontend origins in production. Serve the API behind HTTPS at deployment; transport security headers such as HSTS should be configured at the HTTPS proxy or hosting platform.

## Application logging

OpsFlow writes structured JSON logs to standard output by default. Each log entry includes a UTC timestamp, severity, logger name, message, and any structured fields such as request ID, HTTP method, path, status code, and request duration.

Configure logging with environment variables:

- `LOG_LEVEL`: `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL` (default: `INFO`).
- `LOG_FORMAT`: `json` or `text` (default: `json`). Use `text` for human-readable local development output.

For example, in Windows PowerShell:

```powershell
$env:LOG_LEVEL = "DEBUG"
$env:LOG_FORMAT = "json"
uvicorn app.main:app --reload
```

## Health and readiness checks

- `GET /health` and `GET /health/live` report whether the API process is alive. These endpoints do not depend on the database.
- `GET /health/ready` executes a lightweight `SELECT 1` against the configured database. It returns HTTP 200 when the database is reachable and HTTP 503 when it is unavailable.

## CSV processing pipeline

The `processing/` package contains reusable components for reading CSV input, validating customer/product/order data, detecting duplicates, and transforming raw values. The duplicate detector includes hash-based exact matching, a Bloom filter pre-check, and fuzzy name matching. The transformer supports reusable cleaning steps such as trimming strings, normalizing names and phone numbers, and parsing boolean, integer, and floating-point fields.

Run the sample pipeline with:

```powershell
python scripts/run_pipeline.py
```

## Tests

Run the complete test suite from the repository root:

```powershell
python -m pytest tests/ -q
```

The test configuration forces the application test engine to use an in-memory SQLite database. Tests must not connect to or modify the database configured in a developer's `.env` file. Migration tests create separate temporary databases.

## Continuous integration

GitHub Actions installs the pinned dependencies, runs the test suite, and verifies that the FastAPI application imports successfully on pushes to the default development branches and pull requests targeting them.

## Repository hygiene

Local virtual environments, SQLite database files, Python bytecode, test caches, and local environment files are excluded through `.gitignore`. Create your own virtual environment locally; do not commit it.
