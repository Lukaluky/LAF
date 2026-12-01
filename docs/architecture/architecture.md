# Architecture

FoundIt is a **layered modular monolith** (one FastAPI application split into business modules) with two small
worker processes from the same codebase, a React web application, PostgreSQL, RabbitMQ, MinIO and Prometheus.

| Diagram | What it shows |
|---|---|
| [Container diagram](container-diagram.md) | All running containers and how they talk |
| [Component diagram](component-diagram.md) | Claim handling and event publication inside the Backend API |
| [Reports component diagram](reports-component-diagram.md) | Monthly reports (Template Method) |
| [Deployment diagram](deployment-diagram.md) | Docker Compose nodes, ports, volumes |
| [Class diagram (claim flow)](claim-flow-class-diagram.png) | State pattern for the item lifecycle (Milestone 3) |

## Containers
| Container | Technology | Responsibility |
|---|---|---|
| Web Application | React 18 + TypeScript, nginx | Screens for students and staff. Holds no business rules. nginx serves the build, proxies `/api` and adds security headers. |
| Backend API | FastAPI, SQLAlchemy 2 | Business rules for FR1, FR3–FR5, FR7, authentication, role and ownership checks, audit log, photos, outbox. |
| Outbox Relay | Python worker | Publishes committed domain events from the `outbox` table to RabbitMQ. |
| Notifier | Python worker | Consumes events and sends emails; retry queue, dead-letter queue, idempotent by message id. |
| Message Broker | RabbitMQ | Topic exchange `laf.events`, queues `notifications.email`, `.retry`, `.dlq`. |
| Database | PostgreSQL 16 + Alembic | Users, items, photo metadata, claims, audit log, outbox, processed messages. |
| Photo Storage | MinIO (S3) | Item photos; the browser loads them through 15-minute presigned URLs. |
| Monitoring | Prometheus | Scrapes metrics of the API, workers and RabbitMQ; evaluates alert rules. |

## Backend modules
Each module has `api → application → domain`, with `infrastructure` implementing ports (ADR-001).
A module calls another only through its public application service.

| Module | Responsibility | Requirement | Pattern |
|---|---|---|---|
| `identity` | Registration, login, JWT, login throttling | QA2 | ADR-006 |
| `items` | Found items, photos, search, item lifecycle | FR1, FR3 | State (ADR-002) |
| `claims` | Claims, approval and handover, rejection | FR5 | Application service + row lock |
| `matching` | Suggestions for a lost item | FR4 | Strategy (ADR-004) |
| `reports` | Monthly statistics, CSV/JSON export | FR7 | Template Method (ADR-005) |
| `notifications` | Event → email, inbox for idempotency | FR4, FR5 | Idempotent consumer (ADR-003) |
| `audit` | Append-only audit log | QA2 | — |
| `shared` | Config, DB session, auth dependency, events/outbox, broker topology, observability | — | Transactional outbox, ports |

## Quality attributes
- **QA2 Security and privacy.** One authentication dependency (JWT), role and ownership checks in the
  application layer, private fields hidden from everyone except finder and staff, denied attempts written to the
  audit log in the same transaction, login throttling. See [security.md](../security.md).
- **QA3 Performance.** Search is one indexed, paginated query (`limit` ≤ 100); photos are served by MinIO, not
  the API; emails are sent by the notifier and never delay a request.
- **Reliability.** Transactional outbox (no lost events), publisher confirms, retry queue with dead-letter queue,
  idempotent consumer, `SELECT … FOR UPDATE` on the item while a claim changes it, health checks and restarts.
- **Observability.** JSON logs with request ids, Prometheus metrics and alert rules. See [observability.md](../observability.md).

## Architecture changes since Milestone 3
| What changed | Why | Driven by |
|---|---|---|
| **RabbitMQ + transactional outbox + relay + notifier** replace the unsent `notification_outbox` table ([ADR-003](../adr/0003-rabbitmq-transactional-outbox.md)) | Emails must be sent without blocking requests, without losing events if the process dies after commit, and with retries when the mail server is down | FR4/FR5, failure: mail server unavailable, failure: crash between commit and publish |
| **Student ID + password with JWT** replaces the `X-User-*` header stub ([ADR-006](../adr/0006-jwt-authentication.md)) | With headers anyone could send `X-User-Role: staff` and approve claims | QA2 |
| **Login throttling** (429 after 5 failures in 5 min) | Password guessing on `/auth/login` | QA2, security risk |
| **Row lock on the item** during claim/approve/reject | Two claims at the same moment both read `AVAILABLE` and both succeeded (reproduced by an integration test) | Implementation problem, QA2 |
| **UUIDs** for items, claims, photos | Sequential ids let anyone enumerate items | QA2 |
| **MinIO photo storage** with presigned URLs and file-signature check | Photos were designed but not built; a renamed file must not be stored as an image | FR1, QA3 |
| **React web application** behind nginx | Users had only Swagger UI; same-origin proxy avoids CORS and hides internal ports | FR1–FR7 usability |
| **Alembic migrations** instead of `create_all` ([ADR-008](../adr/0008-compose-deployment-and-migrations.md)) | `create_all` cannot change an existing schema | Deployment readiness |
| **Docker Compose for the whole system**, secrets in `.env` ([ADR-008](../adr/0008-compose-deployment-and-migrations.md)) | One reproducible start command; no secrets in Git | C3, deployment readiness |
| **JSON logs, request ids, Prometheus, `/ready`** ([ADR-007](../adr/0007-observability-logs-metrics.md)) | Failures in the workers or the broker were invisible from the API | Observability |
| **`matching` module** (Strategy) and **`reports` module** (Template Method) | Suggestions for owners; monthly statistics for staff | FR4, FR7 |
| **Owner-identified notification** (`owner_student_id` on an item) | A found student card should notify its owner directly | New requirement from the team (FR4 extension) |

## Alternative considered: microservices
Rejected (ADR-001) because of C3: several services and databases are too much to run for four students, and
authorization and audit logging would be distributed. RabbitMQ is used only between the monolith and its own
workers, not between separately deployed services.

## Not implemented (Milestone 1 scope)
Stored lost reports with automatic match emails (FR4 is on request only), the 90-day flag job (FR6, the state
exists), anonymisation after 12 months (C1), University SSO and the Campus Building Directory.
