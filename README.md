# Campus Lost-and-Found System

**Team:** FoundIt (course group LAF) · Software Architecture course project, SDU

## Problem
Items lost on campus end up at several unconnected places (security desk, library, dormitory reception, lecture-hall staff), each with its own paper log or chat. Owners do not know where to look, finders do not know whom to give items to, and staff cannot reliably verify that a claimant is the real owner. Many items are never returned.

**Goal:** one web system where every found item is registered once, owners can find or be matched with their item, and every handover is verified and recorded.

## Team members
| Name | Student ID |
|---|---|
| Bulatkan Lukman | 220107143 |
| Turuunbyek Nuralibyek | 220107137 |
| Sanzharyk Sayat | 200107052 |
| Issabek | 230107061 |

## Milestone 3 prototype — implemented user flow
**Report and claim a found item:** a finder registers a found item → the owner finds it and submits a claim with
proof → lost-and-found staff approve the claim and record the handover → the item is `RETURNED`, the owner is
notified, and every denied action is in the audit log.

### Setup and run
Requires Python 3.11+.
```bash
cd backend
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload                         # API on http://127.0.0.1:8000
```
Open **http://127.0.0.1:8000/docs** (Swagger UI). Authentication is an SSO stub: fill `X-User-Id` and
`X-User-Role` (`owner` | `staff` | `admin`) on each request.

Run the whole flow from a second terminal and see every request/response:
```bash
python scripts/demo_flow.py
```
Data is stored in `backend/laf.db` (SQLite). To use PostgreSQL instead:
`pip install "psycopg[binary]"` and `export LAF_DATABASE_URL=postgresql+psycopg://user:pass@localhost/laf`.

### Tests
```bash
cd backend
pytest -v          # 24 tests, no database server, no email, no network
```

### API
| Method | Path | Who | What |
|---|---|---|---|
| POST | `/items` | any user | report a found item (FR1) |
| GET | `/items?q=` | any user | search items; private details only for staff (FR3, QA2) |
| GET | `/items/{id}` | any user | item details |
| POST | `/items/{id}/claims` | owner | submit a claim (FR5) |
| GET | `/claims?status=PENDING` | staff | claim queue |
| POST | `/claims/{id}/approve` | staff | verify owner, record handover → item `RETURNED` |
| POST | `/claims/{id}/reject` | staff | reject → item back to `AVAILABLE` |
| GET | `/audit` | staff | audit log (allowed and denied actions) |

### Design pattern
**State** for the item lifecycle — see [ADR-002](docs/adr/0002-state-pattern-item-lifecycle.md) and
`backend/app/modules/items/domain/states.py`.

![Class diagram](docs/architecture/claim-flow-class-diagram.png)

## Architecture
Layered **modular monolith**: a React web app, one FastAPI (Python) Backend API split into business modules, a background worker from the same codebase, PostgreSQL and S3-compatible photo storage.

![Container diagram](docs/architecture/container-diagram.png)

- Architecture overview: [`docs/architecture/architecture.md`](docs/architecture/architecture.md)
- Decisions: [ADR-001](docs/adr/0001-layered-modular-monolith.md) (amended for Milestone 3), [ADR-002](docs/adr/0002-state-pattern-item-lifecycle.md)
- Diagram source (Graphviz): `docs/architecture/container-diagram.dot`

## Repository structure
```
backend/
  app/                FastAPI application (Python package)
    modules/          one folder per business module
      identity/  items/  lost_reports/  matching/
      claims/  notifications/  reports/  audit/
        api/ application/ domain/ infrastructure/
    shared/           config, DB session, auth dependency
    worker/           background job runner
frontend/
  src/ pages/ components/ api/
docs/
  architecture/       container diagram + overview
  adr/                architecture decision records
```

## Tech stack
Python 3.11+ · FastAPI · SQLAlchemy 2 · SQLite (prototype) / PostgreSQL (target) · pytest · S3-compatible storage · React (frontend)

## Status
Milestone 3 — working prototype of the claim flow (items, claims, audit, notifications modules).
Not yet built: React web app, background worker, SSO adapter, photo storage, matching, reports.
