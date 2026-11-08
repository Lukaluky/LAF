# Module: items

**Responsibility:** Register found items, photos, private fields, status changes, handover record, 90-day flag.
**Covers:** FR1, FR3, FR6

## Layers
- `api/` – FastAPI routers and Pydantic request/response schemas. No business rules.
- `application/` – use cases; role checks happen here before any change.
- `domain/` – entities and rules of this module (no FastAPI/SQLAlchemy imports).
- `infrastructure/` – SQLAlchemy repositories (PostgreSQL) and adapters to external systems.

## Rule
Other modules may call only this module's public service in `application/`.
They must not import its `domain/` or `infrastructure/` code or read its tables directly.
