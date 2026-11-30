# Component diagram: matching and claims inside the Backend API

```mermaid
flowchart TB
    client["Client (Swagger UI)"]
    subgraph api["Backend API"]
        auth["get_current_user<br/>JWT check (shared/auth)"]
        mr["matching router<br/>GET /matches"]
        cr["claims router"]
        ms["MatchingService"]
        scorer["MatchScorer"]
        strategies["Strategies:<br/>Category, Keyword, Location, Date"]
        cs["ClaimService"]
        is["ItemService"]
        state["Item + ItemState<br/>(State pattern)"]
        audit["AuditService"]
        outbox["OutboxPublisher"]
        repos["SQLAlchemy repositories"]
    end
    db[("PostgreSQL")]
    client --> mr
    client --> cr
    mr --> auth
    cr --> auth
    mr --> ms
    cr --> cs
    ms --> scorer --> strategies
    ms -- "search()" --> is
    cs -- "reserve, handover, release" --> is
    cs --> audit
    cs --> outbox
    is --> state
    is --> repos
    cs --> repos
    audit --> db
    outbox --> db
    repos --> db
```
