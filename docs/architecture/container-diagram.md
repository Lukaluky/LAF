# Container diagram (current implementation)

```mermaid
flowchart TB
    user["Owner / Finder<br/>[Person]"]
    staff["Lost-and-Found Staff<br/>[Person]"]
    subgraph system["Campus Lost-and-Found System"]
        api["Backend API<br/>FastAPI modular monolith"]
        relay["Outbox relay<br/>Python process"]
        notifier["Notifier<br/>Python process"]
        broker[["RabbitMQ<br/>laf.events, retry, DLQ"]]
        db[("PostgreSQL")]
        files[("MinIO<br/>photos")]
    end
    email["Email service (SMTP)<br/>Mailpit in development<br/>[External]"]
    user -- "REST/JSON + JWT" --> api
    staff -- "REST/JSON + JWT" --> api
    user -- "loads photos by presigned URL" --> files
    api -- "data, audit, outbox in one transaction" --> db
    api -- "uploads photos" --> files
    relay -- "reads outbox" --> db
    relay -- "publishes events" --> broker
    notifier -- "consumes events" --> broker
    notifier -- "processed_messages" --> db
    notifier -- "sends email" --> email
```

The React web application, University SSO and Campus Building Directory are planned and not implemented.
Users currently call the API through Swagger UI.
