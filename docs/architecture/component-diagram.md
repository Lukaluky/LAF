# Component diagram: claim handling and event publication inside the Backend API

This is the most important part of the system: it decides who gets an item (QA2) and must never lose the
notification that follows a decision (ADR-003).

```mermaid
flowchart TB
    web["Web Application<br/>(React SPA)"]
    subgraph api["Backend API (FastAPI)"]
        mw["RequestContextMiddleware<br/>request id, access log, HTTP metrics"]
        auth["get_current_user<br/>JWT check (shared/auth)"]
        cr["claims router<br/>POST /items/{id}/claims<br/>POST /claims/{id}/approve|reject"]
        ir["items router<br/>POST /items, photos, search"]
        cs["ClaimService<br/>staff guard, orchestration"]
        is["ItemService<br/>public API of items module"]
        state["Item + ItemState<br/>(State pattern, ADR-002)"]
        audit["AuditService<br/>allowed / denied"]
        outbox["OutboxPublisher<br/>(EventPublisher port)"]
        repos["SQLAlchemy repositories<br/>SELECT … FOR UPDATE on items"]
        storage["MinioPhotoStorage<br/>(PhotoStorage port)"]
        uow["session_scope<br/>one transaction per request"]
    end
    db[("PostgreSQL")]
    minio[("MinIO")]
    relay["Outbox Relay"]

    web --> mw --> cr & ir
    cr --> auth
    ir --> auth
    cr --> cs
    ir --> is
    cs -- "reserve / handover / release" --> is
    cs --> audit
    cs --> outbox
    is --> state
    is --> outbox
    is --> repos
    is --> storage --> minio
    cs --> repos
    audit --> uow
    outbox --> uow
    repos --> uow
    uow --> db
    relay -. "reads outbox rows" .-> db
```

| Component | Responsibility | Pattern / rule |
|---|---|---|
| `ClaimService` | Submit, approve, reject; staff check; writes audit rows and events | Application service, ADR-001 |
| `ItemService` | Only entry point to items for other modules; locks the item row while a claim changes it | ADR-001 dependency rule |
| `Item` + `ItemState` | Allowed status transitions | State (ADR-002) |
| `OutboxPublisher` | Writes events into the same transaction as the change | Transactional outbox (ADR-003) |
| `AuditService` | Append-only audit log; denied attempts survive because `session_scope` commits on `PermissionDenied` | QA2 |
| Repositories, `MinioPhotoStorage` | Infrastructure behind ports (`ItemRepository`, `PhotoStorage`) | Ports and adapters |

Another component view, for the reports module (Template Method), is in
[reports-component-diagram.md](reports-component-diagram.md).
