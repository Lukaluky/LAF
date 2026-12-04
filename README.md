# FoundIt — Campus Lost-and-Found System

**Team:** FoundIt (course group LAF) · Software Architecture course project, SDU

## Purpose
Items lost on campus end up at several unconnected places (security desk, library, dormitory reception), each with
its own paper log or chat. Owners do not know where to look, finders do not know whom to give items to, and staff
cannot reliably verify that a claimant is the real owner.

**FoundIt** is one web system where every found item is registered once, owners can search or get suggestions,
an owner is emailed automatically when someone finds an item with their student ID, and every handover is verified
by staff and recorded in an audit log.

## Team members
| Name | Student ID |
|---|---|
| Bulatkan Lukman | 220107143 |
| Turuunbyek Nuralibyek | 220107137 |
| Sanzharyk Sayat | 200107052 |
| Issabek | 230107061 |

## Main functionality
| Who | Feature | Requirement |
|---|---|---|
| Student | Register / log in with student ID and password | QA2 |
| Finder | Report a found item with up to 3 photos; optionally enter the owner's student ID | FR1 |
| Owner | Gets an email at `<student_id>@stu.sdu.edu.kz` when an item is registered with their ID (RabbitMQ) | FR4 |
| Owner | Search found items; "I lost something" → up to 5 suggestions (Strategy pattern) | FR3, FR4 |
| Owner | Claim an item with proof of ownership; follow claims under *My activity* | FR5 |
| Staff | Claims queue: proof next to the finder's private details; approve (handover) or reject; owner is emailed | FR5 |
| Staff | Monthly report with CSV/JSON export (Template Method) | FR7 |
| Staff | Audit log of every decision and every denied attempt | QA2 |

## Technologies
**Frontend:** React 18, TypeScript, Vite, nginx ·
**Backend:** Python 3.11, FastAPI, SQLAlchemy 2, Alembic, PyJWT, bcrypt, pika, MinIO SDK, prometheus-client ·
**Infrastructure:** PostgreSQL 16, RabbitMQ 3.13, MinIO (S3), Mailpit, Prometheus, Docker Compose ·
**Tests:** pytest (unit, API, PostgreSQL integration), end-to-end script

## Quick start (Docker)
Requires Git, Docker Desktop and Python 3.11+ (for tests and the demo script). Full guide: [docs/deployment.md](docs/deployment.md).

```bash
git clone https://github.com/Lukaluky/LAF.git
cd LAF
cp .env.example .env                 # PowerShell: Copy-Item .env.example .env ; then replace the change-me values
docker compose up -d --build --wait  # builds and starts 9 containers; the database is migrated automatically
```

| Open | What |
|---|---|
| http://localhost:8080 | **Web application** — staff login: `LAF_STAFF_ID` / `LAF_STAFF_PASSWORD` from `.env`; students register |
| http://localhost:8025 | Mailpit — all emails sent by the system |
| http://localhost:8000/docs | API (Swagger UI) |
| http://localhost:15672 | RabbitMQ management |
| http://localhost:9090 | Prometheus (metrics, alerts) |

Fill the database with demo data (12 students, 20 items with photos, 10 claims; safe to run twice):
```bash
pip install httpx
python backend/scripts/seed_demo_data.py
```
Demo accounts: students `220107143`, `220107137`, `200107052`, `230107061`, `220107101` … `220107108`, password
`password123`; staff: `LAF_STAFF_ID` / `LAF_STAFF_PASSWORD` from `.env`.

Check the whole running system end to end (web server → API → PostgreSQL, MinIO, RabbitMQ → email):
```bash
python backend/scripts/demo_flow.py
```

## Tests
```bash
cd backend
pip install -r requirements.txt
pytest
```
Result: **79 passed, 4 skipped** (the 4 PostgreSQL integration tests run when the database is available):
```bash
# with docker compose running; PowerShell: $env:LAF_TEST_DATABASE_URL="..."; pytest
LAF_TEST_DATABASE_URL="postgresql+psycopg://laf:<POSTGRES_PASSWORD>@127.0.0.1:5433/laf_test" pytest
```
Result: **83 passed**. What each test protects: [docs/testing.md](docs/testing.md).

## Documentation
| Topic | Link |
|---|---|
| Architecture overview and changes since Milestone 3 | [docs/architecture/architecture.md](docs/architecture/architecture.md) |
| Container diagram | [docs/architecture/container-diagram.md](docs/architecture/container-diagram.md) |
| Component diagram (claims + events) | [docs/architecture/component-diagram.md](docs/architecture/component-diagram.md) |
| Component diagram (reports) | [docs/architecture/reports-component-diagram.md](docs/architecture/reports-component-diagram.md) |
| Deployment diagram | [docs/architecture/deployment-diagram.md](docs/architecture/deployment-diagram.md) |
| Architecture decision records | [docs/adr/](docs/adr/) |
| Deployment instructions | [docs/deployment.md](docs/deployment.md) |
| Security plan | [docs/security.md](docs/security.md) |
| Observability plan | [docs/observability.md](docs/observability.md) |
| Testing | [docs/testing.md](docs/testing.md) |

### Architecture decisions
| ADR | Decision |
|---|---|
| [ADR-001](docs/adr/0001-layered-modular-monolith.md) | Layered modular monolith with one PostgreSQL database |
| [ADR-002](docs/adr/0002-state-pattern-item-lifecycle.md) | State pattern for the item lifecycle |
| [ADR-003](docs/adr/0003-rabbitmq-transactional-outbox.md) | RabbitMQ with transactional outbox, retries, DLQ, idempotent consumer |
| [ADR-004](docs/adr/0004-strategy-pattern-matching.md) | Strategy pattern for match suggestions |
| [ADR-005](docs/adr/0005-template-method-monthly-reports.md) | Template Method for monthly reports |
| [ADR-006](docs/adr/0006-jwt-authentication.md) | Student ID + password, JWT, login throttling |
| [ADR-007](docs/adr/0007-observability-logs-metrics.md) | JSON logs with request ids, Prometheus metrics and alerts |
| [ADR-008](docs/adr/0008-compose-deployment-and-migrations.md) | Docker Compose behind nginx, Alembic migrations, secrets in `.env` |

### Design patterns in the code
| Pattern | Where |
|---|---|
| State | `backend/app/modules/items/domain/states.py` |
| Strategy | `backend/app/modules/matching/domain/strategies.py` |
| Template Method | `backend/app/modules/reports/domain/report.py` |
| Transactional outbox | `backend/app/shared/events.py`, `backend/app/worker/relay.py` |
| Idempotent consumer, retry + dead-letter queue | `backend/app/modules/notifications/application/handler.py`, `backend/app/worker/notifier.py` |
| Ports and adapters (repositories, photo storage, mailer, throttle) | `*/application/ports.py`, `*/infrastructure/` |
| Unit of work (one transaction per request) | `backend/app/shared/db.py` (`session_scope`) |
| Pessimistic locking | `SqlAlchemyItemRepository.get(for_update=True)` |

## API
All ids are UUIDs. Every route except `/auth/*`, `/health`, `/ready` needs `Authorization: Bearer <token>`.

| Method | Path | Who | What |
|---|---|---|---|
| POST | `/auth/register`, `/auth/login` | anyone | get a JWT (login: 429 after 5 failures) |
| GET | `/auth/me` | user | profile and notification email |
| POST | `/items` | user | report a found item, optional `owner_student_id` |
| POST | `/items/{id}/photos` | finder, staff | upload a photo (JPEG/PNG/WebP, ≤ 5 MB, ≤ 3) |
| GET | `/items?q=&limit=&offset=` | user | search (paginated); private fields only for finder and staff |
| GET | `/items/for-me`, `/items/reported`, `/items/{id}` | user | found with my ID, reported by me, details |
| GET | `/matches?category=&location=&keywords=&lost_on=` | user | up to 5 suggestions |
| POST | `/items/{id}/claims` | user | submit a claim |
| GET | `/claims/mine` | user | my claims |
| GET | `/claims?status=` | staff | claim queue |
| POST | `/claims/{id}/approve`, `/claims/{id}/reject` | staff | handover / rejection |
| GET | `/reports/monthly`, `/reports/monthly/export` | staff | monthly report, CSV/JSON |
| GET | `/audit` | staff | audit log |
| GET | `/health`, `/ready`, `/metrics` | — | liveness, readiness, Prometheus metrics |

## Repository structure
```
docker-compose.yml      whole system (9 containers)
.env.example            every configuration variable (copy to .env)
deploy/prometheus/      scrape config and alert rules
frontend/               React + TypeScript web app, nginx config, Dockerfile
backend/
  app/
    modules/            identity, items, claims, matching, reports, notifications, audit
                        (each: api / application / domain / infrastructure)
    shared/             config, DB session, JWT auth, events + outbox, RabbitMQ topology, observability
    worker/             relay.py (outbox → RabbitMQ), notifier.py (RabbitMQ → email)
  migrations/           Alembic migrations
  scripts/             seed_demo_data.py (demo data), demo_flow.py (end-to-end check)
  tests/                unit, API and integration/ (PostgreSQL) tests
docs/
  architecture/         architecture overview, container, component, deployment diagrams
  adr/                  ADR-001 … ADR-008
  deployment.md  security.md  observability.md  testing.md
```

## Known limitations
- **Student IDs are not verified.** Anyone can register with another student's ID and see items found for it.
  Planned: University SSO or a one-time code sent to the student email.
- FR4 suggestions are on request only; lost reports are not stored and owners are not emailed about new matches.
- The 90-day flag job (FR6) and anonymisation after 12 months (C1) are not scheduled (the `FLAGGED` state exists).
- Single-host deployment: no TLS, no replicas, no automated backups; login throttling is per API process.
- Alerts are visible in Prometheus only (no Alertmanager notifications).

## Team contributions
| Member | Contribution | Repository evidence |
|---|---|---|
| Bulatkan Lukman | Authentication (JWT, bcrypt, login throttling), UUIDs, MinIO photos with signature check, RabbitMQ outbox relay and notifier with retries/DLQ/idempotency, React web app, Docker Compose + Alembic + nginx, JSON logging and Prometheus, PostgreSQL integration tests, ADR-003/006/007/008 | `7b617fe`, `e9cc579`, branch `release/final-defense`; Milestone 3 base `6be40f3` |
| Sanzharyk Sayat | Match suggestions (Strategy pattern), matching and failure tests, Milestone 4 documentation, ADR-004 | `2f79115`, `48714f2`, `6cac6ad`, PR #2 `feature/sanzharyk-match-suggestions`; ItemReturned event `25f0eb4` on `feature/item-returned-event` (not merged) |
| Issabek | Monthly reports and CSV/JSON export (Template Method), report tests, ADR-005, reports component diagram | `8d25834`, `0a75e4d`, `03cbe74`, `1474168`, branch `feature/issabek-reports` |
| Turuunbyek Nuralibyek | Finder confirmation email for registered found items, with tests (AI-assisted) | `f7480ef`, branch `feature/finder-email` |
