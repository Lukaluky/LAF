# ADR-005: Generate monthly reports with the Template Method pattern

**Status:** Accepted (Milestone 4)

## Context
FR7 requires administrators and staff to generate monthly lost-and-found statistics (items reported, items returned, items still stored, average days to return, and category breakdown) and export the report as CSV or JSON.
Both formats must apply the same period validation and metric calculation rules, while QA2 requires that denied attempts by non-staff users are recorded in the audit log and private item fields never appear in any export.

## Decision
Use the **Template Method** pattern (GoF) in `backend/app/modules/reports/domain/report.py`:
- `MonthlyReportGenerator` defines the fixed template method `generate(items, year, month)`:
  1. `_validate_period(year, month)` checks year and month bounds.
  2. `_build_report(items, year, month)` computes monthly totals and category breakdowns once.
  3. `_render(report)` is an abstract step implemented by subclasses (`JsonReportGenerator`, `CsvReportGenerator`).
- `ReportService` in `application/service.py` enforces staff/admin role checks via `AuditService`, reads items strictly through `ItemService.list_all()` (ADR-001), and maps them to pure `ReportItem` records so `reports/domain` stays independent of `items` and frameworks.
- `CsvReportGenerator` neutralizes leading formula characters (`=`, `+`, `-`, `@`) before writing CSV cells.

## Reasons
- Keeps validation and metric calculation in one place so JSON and CSV outputs cannot diverge.
- Adding a new export format (for example TSV or Markdown) only requires a new subclass implementing `_render`.
- Keeps `reports/domain` free of FastAPI, SQLAlchemy, and cross-module domain imports.

## Alternatives considered
- **Separate JSON and CSV formatter functions in `api/router.py`:** puts aggregation logic in the API layer, breaks ADR-001, and duplicates metric calculation.
- **Direct SQL `GROUP BY` query inside `reports`:** couples `reports` to the `items` database table, breaking module boundaries from ADR-001, and skips domain unit testing without a database.

## Consequences
- Positive: single source of truth for monthly calculations, easy to extend with new export formats, fast unit tests without a database.
- Negative: reads all items through `ItemService.list_all()` into memory, which would need SQL-level aggregation or caching if the item catalogue grows very large.
