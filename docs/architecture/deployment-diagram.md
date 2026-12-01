# Deployment diagram (Docker Compose on one host)

```mermaid
flowchart TB
    user["User's browser<br/>student or staff"]

    subgraph host["Host machine — Docker Engine, project 'laf' (docker-compose.yml)"]
        subgraph net["Docker network laf_default"]
            frontend["frontend<br/>nginx 1.27 + React build<br/>:80 → host :8080"]
            api["api<br/>laf-backend image (uvicorn)<br/>alembic upgrade head on start<br/>:8000 → 127.0.0.1:8000"]
            relay["relay<br/>laf-backend image<br/>metrics :9100"]
            notifier["notifier<br/>laf-backend image<br/>metrics :9100"]
            pg[("postgres 16-alpine<br/>volume pgdata<br/>:5432 → 127.0.0.1:5433")]
            mq[["rabbitmq 3.13-management<br/>volume rabbitdata<br/>UI :15672 → 127.0.0.1"]]
            minio[("minio<br/>volume miniodata<br/>S3 :9000 → host :9000<br/>console → 127.0.0.1:9001")]
            mail["mailpit<br/>SMTP :1025<br/>UI → 127.0.0.1:8025"]
            prom["prometheus v2.54<br/>→ 127.0.0.1:9090"]
        end
    end
    smtp["Real SMTP server<br/>[External, optional]<br/>e.g. Gmail"]

    user -- "HTTP :8080" --> frontend
    frontend -- "/api/* proxy" --> api
    user -- "GET presigned photo URL :9000" --> minio
    api --> pg
    api --> minio
    relay --> pg
    relay --> mq
    notifier --> mq
    notifier --> pg
    notifier -- "SMTP (default)" --> mail
    notifier -. "SMTP + STARTTLS if LAF_SMTP_* set" .-> smtp
    prom -.-> api & relay & notifier & mq
```

| Node | Image | Data | Exposed |
|---|---|---|---|
| frontend | built from `frontend/Dockerfile` | — | `8080` (public entry point) |
| api | built from `backend/Dockerfile` (non-root) | — | `127.0.0.1:8000` (Swagger UI for developers) |
| relay, notifier | same image as api | — | not exposed |
| postgres | `postgres:16-alpine` | volume `pgdata` | `127.0.0.1:5433` |
| rabbitmq | `rabbitmq:3.13-management-alpine` | volume `rabbitdata` | `127.0.0.1:15672` (management UI) |
| minio | `cgr.dev/chainguard/minio` (pinned by digest) | volume `miniodata` | `9000` (presigned photo URLs), `127.0.0.1:9001` (console) |
| mailpit | `axllent/mailpit` | in memory | `127.0.0.1:8025` |
| prometheus | `prom/prometheus:v2.54.1` | in container | `127.0.0.1:9090` |

Configuration and secrets come from `.env` (see [deployment.md](../deployment.md)). There is no public cloud
deployment; the same Compose file runs on any host with Docker.
