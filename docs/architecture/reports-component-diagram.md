# Component diagram: reports module inside the Backend API

```mermaid
flowchart TB
    staff["Staff / Administrator"]
    subgraph api["Backend API"]
        auth["get_current_user<br/>JWT check (shared/auth)"]
        rr["reports router<br/>GET /reports/monthly<br/>GET /reports/monthly/export"]
        rs["ReportService<br/>role check + orchestration"]
        gen["MonthlyReportGenerator<br/>(Template Method)"]
        json["JsonReportGenerator"]
        csv["CsvReportGenerator<br/>(CSV injection guard)"]
        is["ItemService.list_all()<br/>(ADR-001 public API)"]
        audit["AuditService"]
        repos["SqlAlchemyItemRepository / AuditRepository"]
    end
    db[("PostgreSQL")]

    staff --> rr
    rr --> auth
    rr --> rs
    rs --> gen
    gen --> json
    gen --> csv
    rs --> is
    rs --> audit
    is --> repos
    audit --> db
    repos --> db
```
