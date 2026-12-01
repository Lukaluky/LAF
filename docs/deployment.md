# Deployment (reproducible local setup)

There is no public deployment. [Deployment diagram](architecture/deployment-diagram.md).

## Option 1: whole system with Docker
Required: Git, Docker Desktop. Python 3.11+ only for the demo script.

```bash
git clone https://github.com/Lukaluky/LAF.git
cd LAF
cp .env.example .env
docker compose up -d --build
```
Open http://localhost:8000/docs. The database tables are created automatically on start.

## Option 2: API only, without Docker
Required: Python 3.11+. Uses SQLite, keeps photos in memory, and sends no email (events stay in the outbox).

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Demo (second terminal, same virtual environment, from backend/)
```bash
python scripts/demo_flow.py
```

## Build and test
- Build (Docker): `docker compose build`
- Test (from backend/): `pytest -v`

## Environment variables
See [.env.example](../.env.example). `LAF_DATABASE_URL`, `LAF_RABBITMQ_URL` and `LAF_S3_*` are set by
`docker-compose.yml`. For anything shared, replace `LAF_JWT_SECRET`, `LAF_STAFF_PASSWORD` and `MINIO_PASSWORD`.
The values in the repository are development defaults only. Never commit `.env`.
