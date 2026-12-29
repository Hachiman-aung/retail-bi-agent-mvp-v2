# City Mart Retail BI Agent v2 Plan

## Direction

Build a City Mart Retail Control Center: a polished internal-operations dashboard that makes the executive readout, branch performance, product/category mix, and inventory action queue immediately legible. Preserve the read-only, synthetic-demo architecture and database connection seam from v1.

## Design

Three possible directions were considered: City Mart Retail Control Center (0.07), Premium Grocery Intelligence (0.06), and Dark Operations Console (0.04). Chosen direction: City Mart Retail Control Center with a premium editorial layer.

- **Design movement:** Retail control-room editorialism: a calm, premium operations desk rather than a generic SaaS grid.
- **Core principles:** 1) decisions before decoration, 2) evidence adjacent to interpretation, 3) brand color reserved for action and status, 4) dense data with generous hierarchy.
- **Color philosophy:** City Mart-inspired purple anchors trust and identity; orange signals commercial energy and calls to action; green means healthy supply; red means intervention; warm ivory keeps long reads comfortable.
- **Layout paradigm:** A persistent brand rail plus a wide, asymmetric evidence canvas. The overview leads with a hero readout, KPI strip, trend/branch split, then action queue.
- **Signature elements:** CM roundel with a three-color slash, amber action bar, and compact mono evidence labels.
- **Interaction philosophy:** Filters are global and calm; every action queue item has a visible reason; AI answers show the selected tool and period.
- **Animation:** Short fade/slide for page transitions and loading; no looping decoration; status changes use restrained color transitions.
- **Typography:** Inter for operational reading and IBM Plex Mono for dates, labels, metrics, and evidence metadata.
- **Brand essence:** City Mart's decision desk for managers who need the next action, not another report. Personality: grounded, decisive, transparent.
- **Brand voice:** Headlines are direct and retail-aware. Example: “The operating picture” and “Three actions need attention today.”
- **Wordmark & logo:** Original CM roundel with an orange/red/green slash; compatible with City Mart's public palette without copying an official logo asset.
- **Signature brand color:** CMHL-inspired deep plum `#3E2361`.

## Implementation approach

- Extend the backend analytics module with executive comparison KPIs, branch/category summaries, and an action queue while keeping all SQL fixed and read-only.
- Keep `backend/app/db.py` as the only database connection seam.
- Refactor the React shell into an overview-led control center with an explicit `Overview`, `Branches`, `Products`, `Inventory`, `AI Assistant`, and `Data & Settings` navigation model, using existing API data where possible and new typed endpoints where useful.
- Add clear previous-period comparisons and action-oriented copy without inventing data.
- Keep the existing Docker Compose, PostgreSQL seed, CI workflow, route manifest, tests, and synthetic-data disclosures.

## Structure

- `backend/app/db.py`: models, engine, session, and connection seam.
- `backend/app/analytics.py`: fixed read-only business calculations.
- `backend/app/assistant.py`: allowlisted question classification.
- `backend/app/main.py`: validated HTTP API and error handling.
- `frontend/src/App.tsx`: product shell and pages.
- `frontend/src/api.ts`: typed API boundary.
- `frontend/src/styles.css`: City Mart control-center design system.
