# Deployment diagram (local Docker Compose)

```mermaid
flowchart TB
    user["User's browser<br/>Swagger UI (no separate frontend yet)"]
    subgraph host["Developer machine running Docker Compose"]
        api["api :8000"]
        relay["relay"]
        notifier["notifier"]
        pg[("postgres :5432<br/>volume pgdata")]
        mq[["rabbitmq :5672 / :15672<br/>volume rabbitdata"]]
        minio[("minio :9000 / :9001<br/>volume miniodata")]
        mail["mailpit :1025 / :8025"]
    end
    smtp["Real SMTP server (optional)<br/>[External]"]
    user -- HTTP --> api
    user -- "photo URLs" --> minio
    api --> pg
    api --> minio
    relay --> pg
    relay --> mq
    notifier --> mq
    notifier --> pg
    notifier --> mail
    notifier -. "if LAF_SMTP_* is set" .-> smtp
```
