from __future__ import annotations

from app.modules.audit.application.service import AuditService
from app.modules.items.application.service import ItemService
from app.modules.reports.domain.report import ExportedReport, MonthlyReport, ReportItem, get_generator
from app.shared.auth import CurrentUser
from app.shared.errors import PermissionDenied


class ReportService:
    def __init__(self, items: ItemService, audit: AuditService) -> None:
        self._items = items
        self._audit = audit

    def monthly_summary(self, user: CurrentUser, year: int, month: int) -> MonthlyReport:
        return self._generate(user, year, month, "json").report

    def export_monthly(self, user: CurrentUser, year: int, month: int, fmt: str = "csv") -> ExportedReport:
        return self._generate(user, year, month, fmt)

    def _generate(self, user: CurrentUser, year: int, month: int, fmt: str) -> ExportedReport:
        self._require_staff(user, year, month)
        generator = get_generator(fmt)
        items = [
            ReportItem(
                category=i.category,
                status=i.status.value,
                found_on=i.found_on,
                returned_at=i.returned_at,
            )
            for i in self._items.list_all()
        ]
        result = generator.generate(items, year, month)
        self._audit.record(user.id, "generate_monthly_report", f"report:{year:04d}-{month:02d}", "allowed")
        return result

    def _require_staff(self, user: CurrentUser, year: int, month: int) -> None:
        if not user.is_staff:
            self._audit.record(user.id, "generate_monthly_report", f"report:{year:04d}-{month:02d}", "denied")
            raise PermissionDenied("Only staff or administrators can generate monthly reports")
