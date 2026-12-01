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

## Implemented user flows
1. **Report and claim a found item:** a finder registers a found item (with up to 3 photos) → the owner finds it
   and submits a claim with proof → staff compare the proof with the private details, approve the claim and record
   the handover → the item is `RETURNED`, the owner gets an email, and every denied action is in the audit log.
2. **Owner known by student ID:** the finder enters the owner's student ID (e.g. from a lost student card) → the API
   stores the item and an `item.owner_identified` event in one transaction → the outbox relay publishes it to
   RabbitMQ → the notifier emails `<student_id>@stu.sdu.edu.kz` with a link to the item.

## Run everything with Docker
Requires Docker Desktop.
```bash
cp .env.example .env        # optional, defaults work
docker compose up -d --build
python backend/scripts/demo_flow.py              # runs the flow above and prints each step
```

| Service | URL | Purpose |
|---|---|---|
| API + Swagger UI | http://localhost:8000/docs | REST API |
| Mailpit | http://localhost:8025 | catches every email sent by the notifier |
| RabbitMQ management | http://localhost:15672 (laf / laf) | exchanges, queues, retry queue, DLQ |
| MinIO console | http://localhost:9001 (laf-minio / laf-minio-secret) | photo bucket `laf-photos` |
| PostgreSQL | localhost:5432 (laf / laf, db `laf`) | database |

Containers: `postgres`, `rabbitmq`, `minio`, `mailpit`, `api`, `relay` (outbox → RabbitMQ), `notifier` (RabbitMQ → SMTP).

**Real emails.** By default all mail goes to Mailpit. To deliver to real inboxes, set `LAF_SMTP_*` in `.env`
(see `.env.example`, e.g. Gmail with an app password) and run `docker compose up -d`.

### Authentication
Student ID + password. `POST /auth/register` (9-digit student ID) or `POST /auth/login` returns a JWT; send it as
`Authorization: Bearer <token>` (in Swagger: **Authorize**). A staff account is created on start from
`LAF_STAFF_ID` / `LAF_STAFF_PASSWORD` (default `staff` / `staff12345`). Students cannot register as staff.
Known limitation: the student ID is not verified by email, so anyone could register with someone else's ID.
University SSO would replace `app/shared/auth.py` only.

### Local run without Docker
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload                         # SQLite, photos in memory, events stay in the outbox
```

### Tests
```bash
cd backend
pytest -v          # no database server, broker, storage or email needed
```

## API
| Method | Path | Who | What |
|---|---|---|---|
| POST | `/auth/register` · `/auth/login` | anyone | get a JWT |
| GET | `/auth/me` | user | profile and notification email |
| POST | `/items` | user | report a found item, optional `owner_student_id` (FR1) |
| POST | `/items/{id}/photos` | finder, staff | upload a photo to MinIO (JPEG/PNG/WebP, ≤ 5 MB, ≤ 3) |
| GET | `/matches?category=&location=&keywords=&lost_on=` | user | up to 5 suggested items, public fields only (FR4) |
| GET | `/items?q=` | user | search; private fields only for finder and staff (FR3, QA2) |
| GET | `/items/for-me` | user | items registered with my student ID |
| GET | `/items/reported` | user | items I reported |
| GET | `/items/{id}` | user | item details with presigned photo URLs |
| POST | `/items/{id}/claims` | user | submit a claim (FR5) |
| GET | `/claims/mine` | user | my claims |
| GET | `/claims?status=PENDING` | staff | claim queue with proof and private details side by side |
| POST | `/claims/{id}/approve` | staff | record handover → item `RETURNED` |
| POST | `/claims/{id}/reject` | staff | reject → item back to `AVAILABLE` |
| GET | `/audit` | staff | audit log (allowed and denied actions) |
| GET | `/reports/monthly?year=&month=` | staff, admin | monthly statistics report (FR7) |
| GET | `/reports/monthly/export?year=&month=&format=csv` | staff, admin | export monthly report as CSV or JSON (FR7) |

All ids of items, claims and photos are UUIDs.

## Messaging (RabbitMQ)
See [ADR-003](docs/adr/0003-rabbitmq-transactional-outbox.md).
- Events: `item.owner_identified`, `claim.submitted`, `claim.approved`, `claim.rejected` on topic exchange `laf.events`.
- **No lost events:** the API writes events to the `outbox` table in the same transaction as the change;
  the relay publishes with publisher confirms and marks rows published afterwards.
- **Idempotent consumer:** `message_id = outbox-<id>`; the notifier stores processed ids in `processed_messages`
  and skips duplicates, so a redelivered or republished event sends one email.
- **Retries:** temporary SMTP/DB errors → `notifications.email.retry` (TTL `LAF_RETRY_DELAY_MS`, then back to the
  main queue), up to `LAF_MAX_RETRIES`; then, or on a permanent error, → `notifications.email.dlq`.

## Design patterns
- **State** for the item lifecycle — [ADR-002](docs/adr/0002-state-pattern-item-lifecycle.md), `backend/app/modules/items/domain/states.py`.
- **Strategy** for match scoring — [ADR-004](docs/adr/0004-strategy-pattern-matching.md), `backend/app/modules/matching/domain/strategies.py`.
- **Transactional outbox** and **idempotent consumer** for events — [ADR-003](docs/adr/0003-rabbitmq-transactional-outbox.md).
- **Template Method** for monthly reports and CSV/JSON export — [ADR-005](docs/adr/0005-template-method-monthly-reports.md), `backend/app/modules/reports/domain/report.py`.

![Class diagram](docs/architecture/claim-flow-class-diagram.png)

## Architecture
Layered **modular monolith** (one FastAPI API split into business modules) plus two small worker processes from
the same codebase, PostgreSQL, RabbitMQ and MinIO (S3-compatible photo storage).

Diagrams: [container](docs/architecture/container-diagram.md) · [component](docs/architecture/component-diagram.md) · [deployment](docs/architecture/deployment-diagram.md)

- Architecture overview: [`docs/architecture/architecture.md`](docs/architecture/architecture.md) · Reports component diagram: [`docs/architecture/reports-component-diagram.md`](docs/architecture/reports-component-diagram.md)
- Decisions: [ADR-001](docs/adr/0001-layered-modular-monolith.md), [ADR-002](docs/adr/0002-state-pattern-item-lifecycle.md), [ADR-003](docs/adr/0003-rabbitmq-transactional-outbox.md), [ADR-004](docs/adr/0004-strategy-pattern-matching.md), [ADR-005](docs/adr/0005-template-method-monthly-reports.md)
- [Deployment](docs/deployment.md) · [Security](docs/security.md) · [Observability](docs/observability.md)

## Repository structure
```
docker-compose.yml    whole system: postgres, rabbitmq, minio, mailpit, api, relay, notifier
backend/
  app/
    modules/          one folder per business module (api / application / domain / infrastructure)
      identity/       register, login, users
      items/          found items, State pattern, photos (MinIO)
      claims/         claims and handover
      notifications/  event → email, inbox for idempotency, SMTP
      audit/          audit log
      matching/       match suggestions (Strategy pattern)
      reports/        monthly statistics and CSV/JSON export (Template Method)
      lost_reports/                           (planned)
    shared/           config, DB session, JWT auth, events + outbox, RabbitMQ topology
    worker/           relay.py (outbox → RabbitMQ), notifier.py (RabbitMQ → email)
  scripts/demo_flow.py
  tests/
frontend/             React web app (planned)
docs/
  architecture/       container diagram + overview
  adr/                architecture decision records
```

## Tech stack
Python 3.11 · FastAPI · SQLAlchemy 2 · PostgreSQL 16 · RabbitMQ 3.13 (pika) · MinIO · JWT + bcrypt · Mailpit · Docker Compose · pytest

## Status
Implemented: items with UUIDs and photos, claims, audit, monthly reports and CSV export (FR7), student ID + password auth, event-driven email notifications
through RabbitMQ with outbox, retries, DLQ and idempotency, full Docker Compose setup.
Match suggestions are available on request.
Not yet built: React web app, stored lost reports and match notifications (rest of FR4), 90-day flag job (FR6),
University SSO.

## Known limitations
- The student ID is not verified, so someone can register with another student's ID.
- Two claims for the same item sent at exactly the same moment are not protected by a row lock.
- Development default passwords are in the repository and must be overridden outside local use.

## Team contributions
| Member | Contribution | Repository evidence |
|---|---|---|
| Bulatkan Lukman | Authentication, photos, UUIDs, RabbitMQ outbox and notifier, Docker Compose | `7b617fe`, `e9cc579`; Milestone 3 base `6be40f3` |
| Sanzharyk Sayat | Match suggestions (Strategy pattern), matching and failure tests, Milestone 4 documentation | `2f79115`, `48714f2`, branch `feature/sanzharyk-match-suggestions`; earlier ItemReturned event work `25f0eb4` on `feature/item-returned-event` (not merged) |
| Turuunbyek Nuralibyek | _to be filled in_ | _commit or pull-request link_ |
| Issabek | Monthly reports and CSV/JSON export (Template Method), report tests, ADR-005 | `8d25834`, `0a75e4d`, `03cbe74`, `1474168`, branch `feature/issabek-reports` |
