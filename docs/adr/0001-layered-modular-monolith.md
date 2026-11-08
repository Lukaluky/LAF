# ADR-001: Build the system as a layered modular monolith with one PostgreSQL database

**Status:** Accepted (17 October 2026) · Amended for Milestone 3 (November 2026)
**Date:** 17 October 2026

## Context
- The system has seven functional requirements (FR1–FR7) that share the same core data: items, lost reports, claims and their statuses.
- QA2 (security and privacy) requires that private fields are never exposed, that no item is released or its status changed without staff rights, and that 100% of denied attempts are written to the audit log.
- QA3 (performance) requires 95% of searches in ≤ 2 s for 200 concurrent users on free-tier hosting.
- C3 limits us to one semester, four students, and free hosting with no paid services.
- Some work must not block the user: emails, match computation, 90-day flagging, anonymisation of closed cases (C1).

## Decision
1. Deploy **one Backend API** (Python, FastAPI) plus **one Background Worker** process built from the same codebase, and **one PostgreSQL database**.
2. Inside the backend, split code into **business modules** (identity, items, lost_reports, matching, claims, notifications, reports, audit). Each module has four layers: `api → application → domain`, with `infrastructure` implementing the data and external-system interfaces.
3. **Dependency rules:**
   - A module may call another module only through that module's public application service. No imports of another module's domain or infrastructure code; no reading another module's tables.
   - `domain` does not depend on FastAPI, SQLAlchemy, the database or external systems.
   - Role checks (staff/admin) are done in the `application` layer, in one shared FastAPI dependency (auth guard), before any state change or read of private fields.
4. External systems (SSO, Email Service, Building Directory) are reached only through adapter interfaces in `infrastructure`.
5. Background jobs are stored in a PostgreSQL job table (no extra message broker).

## Alternatives considered
- **Microservices** (separate services and databases for items, claims, matching, notifications). Rejected: needs several deployments and a message broker on free hosting, makes the audit log and authorization checks distributed, and is too much operational work for four students in one semester.
- **Unstructured monolith** (controllers calling the database directly). Rejected: role checks and audit logging would be spread across many files, which risks missing one path and failing QA2; parallel work by four members would cause constant merge conflicts.
- **Separate database per module inside the monolith.** Rejected: cross-module search and monthly reports (FR3, FR7) would need joins across databases; one schema per module in one database gives enough separation.

## Consequences
**Positive**
- One deployment and one database fit free-tier hosting (C3).
- One place to enforce authorization and write the audit log in the same transaction as the change, which directly supports QA2.
- Search is an in-process call to PostgreSQL full-text search with indexes; no network hops between services, which supports QA3.
- Modules give each member a clear area to work in and can be extracted into services later if ever needed.

**Negative**
- The whole backend scales and is deployed as one unit; a bug in one module can take down the API.
- Module boundaries are enforced only by convention and code review (later we may add a lint rule for forbidden imports).
- The shared database is a single point of failure; free-tier backups are limited.
- The worker and API share code, so a change to a module's service must be checked for both processes.

## Amendment — Milestone 3 (prototype)
The decision itself is **unchanged**: one FastAPI modular monolith, modules with `api → application → domain`
layers, `infrastructure` behind ports, one relational database. The prototype implements it with these
temporary scope limits:

| Original decision | In the Milestone 3 prototype | Why |
|---|---|---|
| PostgreSQL | **SQLite** by default; the same SQLAlchemy models run on PostgreSQL by setting `LAF_DATABASE_URL` | zero-setup run for graders and teammates (C3); no PostgreSQL-only features are used yet |
| Background Worker + PostgreSQL job table | API writes notifications to a **`notification_outbox` table** in the same transaction; the worker that sends them is not built yet | keeps the job-table idea from point 5; no email is sent during tests |
| University SSO | **Stub**: `X-User-Id` / `X-User-Role` headers read by the single auth dependency (`app/shared/auth.py`) | SSO access is not available to students; only one file changes when the real adapter is added |
| PostgreSQL full-text search | `LIKE` search on title/category/location | enough for the demo; QA3 search index is still planned |
| Modules | Implemented: `items`, `claims`, `audit`, `notifications`. Others remain empty skeletons | one coherent user flow was required for Milestone 3 |

New consequence: the per-request transaction (`app/shared/db.py`) commits on success **and** on
`PermissionDenied`, so the audit row of a denied attempt is never rolled back (QA2).
