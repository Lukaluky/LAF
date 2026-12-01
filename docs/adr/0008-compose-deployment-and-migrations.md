# ADR-008: Deploy with Docker Compose behind nginx and migrate the schema with Alembic

**Status:** Accepted (Milestone 4)

## Context
- The system has a React web app, an API, two workers, PostgreSQL, RabbitMQ, MinIO, a mail catcher and Prometheus.
  The instructor must be able to start all of it from a clean clone with documented steps (deployment readiness).
- Until now tables were created by `create_all` on every start. That cannot change an existing table, so the
  first schema change would break existing databases.
- Secrets (database, broker, storage, JWT, staff password) must not be in the repository.
- Hosting must be free (C3).

## Decision
- **One `docker-compose.yml`** starts everything. Images are built from `backend/Dockerfile` (Python, non-root user)
  and `frontend/Dockerfile` (Node build stage, then nginx).
- **nginx** serves the React build and proxies `/api/*` to the API, so the browser talks to one origin (no CORS)
  and nginx adds security headers (CSP, `X-Frame-Options`, `nosniff`).
- **Only the web app (8080) and photo storage (9000) are published on all interfaces.** Admin UIs and the database
  are bound to `127.0.0.1`; the broker port is not published.
- **Alembic** owns the PostgreSQL schema (`backend/migrations`). The API container runs `alembic upgrade head`
  before starting; workers wait until the API is healthy. `create_all` is used only for SQLite in tests.
- **Configuration** comes from `.env` (git-ignored). `.env.example` lists every variable; Compose refuses to start
  if a required secret is missing (`${VAR:?}`).
- Containers have health checks and `restart: unless-stopped`; start order uses `depends_on: service_healthy`.
- Third-party images are pinned to versions (MinIO by digest: the official `minio/minio` images are no longer
  publicly pullable, so the free Chainguard build of the same server is used).

## Reasons
- One command that works the same on every machine; nothing to install except Docker.
- Versioned migrations make schema changes repeatable and reviewable; an integration test checks that the
  migrations match the models.
- Same-origin proxy removes a whole class of CORS and cookie problems and hides internal ports.

## Alternative considered
- **Managed cloud (Render/Railway + managed Postgres):** free tiers do not include RabbitMQ and MinIO together
  and sleep after inactivity; the team could not guarantee it would run during the defense.
- **Kubernetes:** far more configuration than the team can maintain (C3).
- **Keep `create_all`:** no way to change existing tables safely.

## Consequences
- Positive: reproducible start from a clean clone; schema history in Git; secrets outside the repository;
  internal services are not exposed.
- Negative: one host is a single point of failure (no replicas, no automated backups); TLS is not configured
  (needed in front of nginx for a real deployment).
