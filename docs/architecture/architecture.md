# Architecture overview

## Containers
| Container | Technology | Responsibility |
|---|---|---|
| Web Application | React SPA (static files) | All screens in the browser. Calls the Backend API; holds no business rules. |
| Backend API | FastAPI modular monolith (Python), REST/JSON | All business rules: items, lost reports, matching, claims, status changes, role checks, audit log, CSV reports. |
| Outbox relay | Python process, same codebase (`app.worker.relay`) | Publishes committed domain events from the `outbox` table to RabbitMQ. |
| Notifier | Python process, same codebase (`app.worker.notifier`) | Consumes events from RabbitMQ and sends emails; retries, DLQ, idempotent by message id. |
| Message Broker | RabbitMQ | Topic exchange `laf.events`, queues `notifications.email`, `.retry`, `.dlq` ([ADR-003](../adr/0003-rabbitmq-transactional-outbox.md)). |
| Database | PostgreSQL | Users, items, photos metadata, claims, audit log, outbox, processed messages. |
| Photo Storage | MinIO (S3-compatible) | Item photos; the browser loads them through short-lived presigned URLs issued by the API. |

External systems: University SSO (planned; the prototype uses student ID + password with JWT), Email Service (notifications), Campus Building Directory (building/room list).

Diagrams: [container](container-diagram.md) · [component](component-diagram.md) · [deployment](deployment-diagram.md)

## Selected architecture: layered modular monolith
The backend is one deployable application divided into business modules. Each module has the layers `api → application → domain`, and `infrastructure` implements repositories and external adapters. Modules talk to each other only through public application services. See [ADR-001](../adr/0001-layered-modular-monolith.md).

### Why it fits
The requirements share one data model (items ↔ reports ↔ claims ↔ statuses), the team is four students with one semester, and hosting must be free (C3). A single deployable with clear internal modules is the simplest structure that still keeps responsibilities separated.

### Quality attributes supported
- **QA2 Security and privacy:** every request passes through the same authentication guard and role check in the application layer before private fields are returned or a status is changed. The audit-log entry is written in the same database transaction as the decision, so a denied attempt cannot be lost.
- **QA3 Performance:** search is a single in-process call from the API to PostgreSQL full-text search over indexed columns, with paginated results and photo thumbnails served directly from object storage. Slow work (emails, matching) runs in the worker so it never delays a search or a form submit.

### Alternative considered: microservices
Rejected mainly because of C3: several services, databases and a message broker cannot be run and maintained by four students on free hosting within one semester, and they would make authorization and audit logging distributed and harder to verify for QA2.

## Changes since Milestone 3
| What changed | Why | Driven by |
|---|---|---|
| RabbitMQ, transactional outbox, relay and notifier replace the unsent notification table | Send email without losing events or blocking requests ([ADR-003](../adr/0003-rabbitmq-transactional-outbox.md)) | FR4, FR5; mail server failure |
| Student ID + password with JWT replaces the `X-User-*` header stub | Headers let any caller claim any identity or role | QA2 |
| UUIDs for items, claims and photos | Identifiers cannot be guessed one after another | QA2 |
| MinIO photo storage with presigned URLs | Photos were designed but not built | FR1 |
| Docker Compose for the whole system | One reproducible start command | C3, deployment readiness |
| `matching` module with Strategy pattern, `GET /matches` | Owners need suggested items ([ADR-004](../adr/0004-strategy-pattern-matching.md)) | FR4 |

Sections above describe the target design. Lost reports, status management beyond claims, CSV reports,
the React application, full-text search and the Building Directory are not implemented yet.
