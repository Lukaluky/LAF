# Container diagram (C4 level 2, implemented system)

```mermaid
flowchart TB
    student["Student (owner / finder)<br/>[Person]"]
    staff["Lost-and-Found Staff<br/>[Person]"]

    subgraph system["FoundIt — Campus Lost-and-Found System"]
        web["Web Application<br/>[React SPA served by nginx]<br/>screens; proxies /api to the API"]
        api["Backend API<br/>[FastAPI modular monolith]<br/>identity, items, claims, matching,<br/>reports, audit; JWT, role checks"]
        relay["Outbox Relay<br/>[Python worker]<br/>outbox table → RabbitMQ"]
        notifier["Notifier<br/>[Python worker]<br/>events → email; retry, DLQ,<br/>idempotent by message_id"]
        broker[["Message Broker<br/>[RabbitMQ]<br/>laf.events, notifications.email,<br/>.retry, .dlq"]]
        db[("Database<br/>[PostgreSQL 16, Alembic]<br/>users, items, claims, audit_log,<br/>outbox, processed_messages")]
        files[("Photo Storage<br/>[MinIO, S3 API]<br/>bucket laf-photos")]
        prom["Monitoring<br/>[Prometheus]<br/>metrics + alert rules"]
    end

    smtp["Email Service<br/>[External, SMTP]<br/>Mailpit in development"]

    student -- "HTTPS (browser)" --> web
    staff -- "HTTPS (browser)" --> web
    web -- "REST/JSON + JWT<br/>/api → :8000" --> api
    student -- "loads photos by presigned URL" --> files
    api -- "SQL: data + audit + outbox<br/>in one transaction" --> db
    api -- "S3 API: upload photos" --> files
    relay -- "SELECT … FOR UPDATE SKIP LOCKED" --> db
    relay -- "AMQP publish (confirms)" --> broker
    broker -- "AMQP consume" --> notifier
    notifier -- "processed_messages" --> db
    notifier -- "SMTP" --> smtp
    prom -. "scrape /metrics" .-> api
    prom -. "scrape :9100" .-> relay
    prom -. "scrape :9100" .-> notifier
    prom -. "scrape :15692" .-> broker
```

| Container | Technology | Responsibility |
|---|---|---|
| Web Application | React 18 + TypeScript, built by Vite, served by nginx | All screens: login/registration, search, report found item with photos, "I lost something" suggestions, claims, staff queue, monthly report, audit log. No business rules. nginx proxies `/api` and adds security headers. |
| Backend API | Python 3.11, FastAPI, SQLAlchemy 2 | All business rules and authorization; writes domain events to the outbox. |
| Outbox Relay | Same codebase, `python -m app.worker.relay` | Publishes committed events to RabbitMQ and marks them published. |
| Notifier | Same codebase, `python -m app.worker.notifier` | Turns events into emails; retry queue, dead-letter queue, inbox table for idempotency. |
| Message Broker | RabbitMQ 3.13 | Topic exchange `laf.events`; durable queues. |
| Database | PostgreSQL 16 | All persistent data; schema versioned with Alembic. |
| Photo Storage | MinIO (S3-compatible) | Item photos; browser reads them with 15-minute presigned URLs. |
| Monitoring | Prometheus 2.54 | Scrapes metrics of all processes and RabbitMQ; evaluates alert rules. |

University SSO and the Campus Building Directory from Milestone 1 are not integrated (see known limitations).
