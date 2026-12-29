# Retail BI Agent

A small AI-assisted retail business intelligence MVP for portfolio and interview demonstrations.

> **Important:** this project uses deterministic synthetic supermarket data. It is not connected to City Mart and must not be connected to confidential business systems without an approved security and integration review.

## What is included

- React + TypeScript + Vite City Mart Retail Control Center with an executive operating readout, previous-period movement, branch and product destinations, category pulse, action queue, filters, loading/error/empty states, and CSV export.
- FastAPI + SQLAlchemy backend with fixed, parameterized read-only analytics queries.
- PostgreSQL in Docker Compose, with SQLite support for tests and a quick local demo.
- Deterministic data generator and idempotent database seed command.
- Limited assistant tools for sales summaries, top products, branch comparisons, sales trends, category performance, inventory risks, City Mart context, and demo-data quality.
- Optional backend-only OpenAI-compatible provider adapter. The demo still works with no API key through the safe rule-based fallback.
- Custom City Mart-compatible BI identity using a purple, orange, red, and green retail palette; the mark is an original product mark, not a copied official logo asset.
- Inventory risk rules with `OK`, `REORDER_SOON`, `STOCKOUT_RISK`, and `INSUFFICIENT_DATA` outcomes.
- Pytest coverage for core endpoints plus a Vitest API-client contract test.
- Assistant questions for sales, products, branches, trends, categories, inventory, City Mart context, and demo-data quality, all routed through fixed read-only tools.

## Run the full demo with Docker

Prerequisites: Docker Engine and Docker Compose v2.

```bash
cp .env.example .env
# Optional: edit .env and add an OpenAI-compatible key.
docker compose up --build
```

Open **http://localhost:3000**. The first startup builds four services:

- `db`: PostgreSQL 16 with a named persistent volume.
- `seed`: waits for PostgreSQL health, creates tables, and loads 5 fictional branches, 120 products, 32,850 sale lines, and 600 inventory rows.
- `backend`: FastAPI on http://localhost:8000.
- `frontend`: Vite on http://localhost:3000.

The Compose file uses health-aware dependencies. The backend does not start until the one-shot seed service completes successfully.

To stop the stack:

```bash
docker compose down
```

To remove the database volume and reseed from scratch:

```bash
docker compose down -v
docker compose up --build
```

Do not use `SEED_RESET=true` against a database containing real business data. This repository is intentionally a demo and the default seed command resets the demo database.

If an older package reports a seed error such as `Key (branch_id)=(1) is not present in table branches`, use the updated package and restart the stack. The seed generator now assigns stable explicit IDs before inserting foreign-key rows:

```bash
docker compose down
docker compose up --build
```

If the old database volume is already inconsistent and contains no data you need, recreate it completely:

```bash
docker compose down -v
docker compose up --build
```

## Sample data options

The project includes both a deterministic generator and a PostgreSQL container. The normal Docker path is:

```text
PostgreSQL container → health check → one-shot seed service → FastAPI backend
```

The `seed` service runs `python -m app.seed`, creates the schema, and loads the synthetic dataset directly into PostgreSQL. To reseed the existing Docker database deliberately:

```bash
SEED_RESET=true docker compose run --rm seed
```

For CSV inspection or offline experimentation, run the standalone generator from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
python scripts/generate_synthetic_data.py
```

It writes `branches.csv`, `products.csv`, `sales.csv`, and `inventory.csv` to `data/generated/`. Those CSVs are ignored by Git because the Docker seed path generates the same deterministic data at startup.

## Local development without Docker

### Backend

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=sqlite:///./retail.db
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

The API is available at http://localhost:8000 and its interactive documentation is at http://localhost:8000/docs.

### Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. Vite proxies `/api` requests to `http://localhost:8000` by default. If the backend is elsewhere, set `API_PROXY_TARGET` for the Vite process or `VITE_API_BASE_URL` for a deployed frontend.

## Optional AI configuration

The assistant makes no external call when `OPENAI_API_KEY` is empty. It uses a deterministic classifier that only maps messages to the allowlisted tools. To enable the optional provider adapter, put these values in the root `.env` file before starting Docker:

```dotenv
OPENAI_API_KEY=your_backend_only_key
OPENAI_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

The key is read by FastAPI only. It is not included in the React bundle or sent to the browser. The model receives a classification request or computed results; it is never given unrestricted database access and never generates executable SQL.

## API overview

| Endpoint | Purpose |
|---|---|
| `GET /health` | Container health check |
| `GET /api/v1/filters` | Branch and category filter metadata |
| `GET /api/v1/dashboard/summary` | Revenue, comparisons, orders, units, profit, basket value, and risk count |
| `GET /api/v1/analytics/sales-trend` | Daily or weekly revenue trend |
| `GET /api/v1/analytics/top-products?limit=5` | Ranked products by revenue |
| `GET /api/v1/analytics/branch-performance` | Branch revenue and order comparison |
| `GET /api/v1/analytics/category-performance` | Category revenue, orders, and unit comparison |
| `GET /api/v1/inventory/risks` | Inventory risk rows and transparent reasons |
| `GET /api/v1/data-quality` | Synthetic dataset counts, period, and limitations |
| `POST /api/v1/assistant/chat` | Safe question classification and evidence response |
| `GET /api/v1/reports/sales.csv` | Filtered transaction-line CSV export |

All date filters are ISO dates. The API validates date ranges, IDs, categories, limits, and assistant message length. Analytics endpoints use fixed SQLAlchemy expressions and parameterized values.

## Data model and rules

The normalized tables are `branches`, `products`, `sales`, and `inventory`.

### Database connection seam

All SQLAlchemy models, engine creation, session creation, and connection URL normalization live in `backend/app/db.py`. To connect an approved City Mart database later, change the `database_url()` / `make_engine()` implementation in that file or set `RETAIL_DATABASE_URL` / `DATABASE_URL`; the analytics, assistant, and frontend modules do not need connection-specific edits. The current Docker demo uses PostgreSQL, while tests can use SQLite.

- Revenue = `quantity × unit_price − discount_amount`.
- Gross profit = revenue − `quantity × unit_cost`.
- Average daily units sold = units in the 30-day lookback / 30 calendar days.
- Reorder point = average daily units sold × lead time + safety stock.
- Days of cover = stock on hand / average daily units sold.
- If average daily sales is zero, the API returns `INSUFFICIENT_DATA` rather than guessing.

The generator uses fictional names, prices, branches, and stock figures. It does not copy City Mart figures.

## Tests and checks

Backend tests:

```bash
cd backend
pip install -r requirements.txt
PYTHONPATH=. pytest -q
```

Frontend checks:

```bash
cd frontend
npm install
npm run test
npm run typecheck
npm run build
```

## GitHub Actions CI/CD

The project includes `.github/workflows/ci.yml`. It runs automatically on pushes to `main` or `master`, pull requests, and manual workflow dispatches.

The workflow has three checks:

1. Backend dependency installation and Pytest execution.
2. Frontend `npm ci`, Vitest, TypeScript validation, and production build.
3. Docker Compose validation plus backend and frontend image builds.

It uses dependency caching, read-only repository permissions, and cancels superseded runs for the same branch or pull request.

## Repository map

```text
retailbi/
├── backend/
│   ├── app/
│   │   ├── analytics.py       # fixed analytics operations
│   │   ├── assistant.py       # allowlisted intent adapter
│   │   ├── db.py              # SQLAlchemy models/session
│   │   ├── main.py            # FastAPI routes
│   │   ├── schemas.py         # Pydantic contracts
│   │   └── seed.py            # deterministic generator and seed
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api.ts             # typed API client
│   │   ├── App.tsx            # pages and UI shell
│   │   └── styles.css         # visual system
│   ├── public/manus-routes.json
│   ├── Dockerfile
│   └── package.json
├── data/README.md
├── .github/workflows/ci.yml
├── docker-compose.yml
├── .env.example
└── README.md
```

## Known limitations

This is a prototype, not an operational planning system. It has no production authentication, enterprise RBAC, write actions, purchase-order creation, forecasting, persistent chat history, or real POS/ERP integration. Inventory rules require business validation. Before using any real data, add a security review, approved connectors, access control, audit logging, backups, rate limiting, and a read-only database role.

## Data source note

The delivered MVP intentionally generates its own synthetic dataset so the demo has all fields needed for branch, profit, and inventory analysis. If a public sales dataset is added later, keep its license and attribution with the raw files and document every synthetic field added during transformation. Do not commit proprietary data.
