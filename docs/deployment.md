# Deployment (Option B: reproducible local deployment)

There is no public deployment. The whole system runs on one machine with Docker Compose
([deployment diagram](architecture/deployment-diagram.md), [ADR-008](adr/0008-compose-deployment-and-migrations.md)).

## Required software
| Software | Version | Needed for |
|---|---|---|
| Git | any | cloning |
| Docker Desktop (or Docker Engine + Compose v2) | Compose ≥ 2.20 | running the system |
| Python | 3.11+ | running the tests and the demo script |
| Node.js | 20+ | only for frontend development without Docker |

Free ports on the host: **8080** (web app), **9000** (photos), and on 127.0.0.1: 8000, 5433, 15672, 9001, 8025, 9090.

## 1. Configure
```bash
git clone https://github.com/Lukaluky/LAF.git
cd LAF
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
```
Edit `.env` and replace every `change-me` value (the example values also work for a local try-out).
`.env` is git-ignored. Compose stops with a clear error if a required value is missing.

| Variable | Required | Meaning |
|---|---|---|
| `POSTGRES_PASSWORD` (+ `POSTGRES_USER`, `POSTGRES_DB`) | yes | database credentials |
| `RABBITMQ_PASSWORD` (+ `RABBITMQ_USER`) | yes | broker credentials |
| `MINIO_PASSWORD` (+ `MINIO_USER`) | yes | photo storage credentials |
| `LAF_JWT_SECRET` | yes | token signing key, ≥ 32 random characters |
| `LAF_STAFF_ID`, `LAF_STAFF_PASSWORD` | yes | staff account created on first start |
| `LAF_ENVIRONMENT` | no (`development`) | `production` refuses unsafe secrets |
| `LAF_PUBLIC_URL` | no (`http://localhost:8080`) | link used in emails |
| `LAF_S3_PUBLIC_ENDPOINT` | no (`http://localhost:9000`) | photo URL host the browser can reach |
| `LAF_SMTP_HOST`, `_PORT`, `_USER`, `_PASSWORD`, `_STARTTLS`, `LAF_MAIL_FROM` | no (Mailpit) | real email delivery |
| `LAF_RETRY_DELAY_MS`, `LAF_MAX_RETRIES` | no (10000, 5) | email retry policy |
| `LAF_LOG_LEVEL` | no (`INFO`) | log level |

## 2. Build and start
```bash
docker compose up -d --build --wait
```
`--wait` returns when every container is healthy (about 1–2 minutes the first time).

**Database setup is automatic:** the `api` container runs `alembic upgrade head` before it starts, so a new
volume gets all tables and an existing one gets new migrations. Buckets and the staff account are also created on start.

## 3. Use
| URL | What |
|---|---|
| http://localhost:8080 | **Web application** (log in as staff with `LAF_STAFF_ID` / `LAF_STAFF_PASSWORD`, or register as a student) |
| http://localhost:8000/docs | API (Swagger UI) |
| http://localhost:8025 | Mailpit — every email sent by the system |
| http://localhost:15672 | RabbitMQ management (`RABBITMQ_USER` / `RABBITMQ_PASSWORD`) |
| http://localhost:9001 | MinIO console (`MINIO_USER` / `MINIO_PASSWORD`) |
| http://localhost:9090 | Prometheus (targets, alerts) |

Demo data (12 students, 20 items with photos, 10 claims in all states; safe to run twice):
```bash
pip install httpx
python backend/scripts/seed_demo_data.py
```
Students `220107143`, `220107101` … `220107108` and the team IDs log in with `password123`.

End-to-end check of the running system (15 steps, including photos in MinIO and emails via RabbitMQ):
```bash
python backend/scripts/demo_flow.py
```

## 4. Test
```bash
cd backend
pip install -r requirements.txt
pytest                                  # unit + API tests, no services needed
```
Integration tests against PostgreSQL (the stack from step 2 must be running):
```bash
# bash
LAF_TEST_DATABASE_URL="postgresql+psycopg://laf:<POSTGRES_PASSWORD>@127.0.0.1:5433/laf_test" pytest tests/integration -v
# PowerShell
$env:LAF_TEST_DATABASE_URL="postgresql+psycopg://laf:<POSTGRES_PASSWORD>@127.0.0.1:5433/laf_test"; pytest tests/integration -v
```
Frontend type check and build: `cd frontend && npm ci && npm run build`.

## 5. Stop, reset, logs
```bash
docker compose logs -f api relay notifier   # logs
docker compose down                          # stop, keep data
docker compose down -v                       # stop and delete all data
```

## Development without Docker (API only)
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload                         # SQLite, photos in memory, events stay in the outbox
cd ../frontend && npm ci && npm run dev               # http://localhost:5173, proxies /api to :8000
```

## Production notes
For a real server: set `LAF_ENVIRONMENT=production` and strong secrets, put a TLS proxy in front of port 8080,
set `LAF_PUBLIC_URL` and `LAF_S3_PUBLIC_ENDPOINT` to public HTTPS addresses, configure real SMTP, and back up the
`pgdata` and `miniodata` volumes.
