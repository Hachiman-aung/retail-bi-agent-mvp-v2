# City Mart Retail BI Agent v2 — Delivery Checklist

- [x] The overview opens as a City Mart Retail Control Center with a clear operating readout, selected period, synthetic-data badge, global filters, and action-oriented hierarchy.
- [x] The City Mart-compatible visual system is applied consistently: original CM mark, deep plum identity, orange commercial accent, green healthy status, red intervention status, warm ivory canvas, and readable mono evidence labels.
- [x] The overview shows data-backed revenue, period comparison, gross profit, orders, average basket value, units sold, and inventory-risk KPIs without hard-coded business numbers.
- [x] The overview includes revenue trend, branch performance, category/product mix, and a visible action queue derived from fixed backend analytics.
- [x] Branch, product/category, inventory, AI assistant, and data/settings destinations have clear navigation and preserve global filters where relevant.
- [x] The backend exposes fixed, validated, read-only analytics for executive comparisons, branch/category performance, product rankings, inventory action signals, and current demo-data quality.
- [x] Previous-period comparisons use the same duration and filters as the selected period and show an explicit neutral state when no comparison data exists.
- [x] The assistant supports sales, product, branch, category, trend, inventory, City Mart context, and demo-data questions through an allowlist only; it never executes arbitrary SQL.
- [x] Date, branch, and category filtering returns useful validation messages and does not surface generic internal-server errors for user mistakes.
- [x] The database connection remains isolated in `backend/app/db.py`, with no connection-specific edits required in analytics, assistant, or frontend modules.
- [x] Docker Compose, synthetic seeding, CI workflow, CSV export, and demo-data disclosures remain functional; Compose YAML and the lockfile-based frontend image install were validated.
- [x] Backend tests, frontend tests, type-check, production build, and package documentation are updated and passing.

Environment note: the current sandbox does not include the Docker CLI, so the final v2 Compose image build must still be run on the user's Docker Desktop machine with `docker compose up --build`.
