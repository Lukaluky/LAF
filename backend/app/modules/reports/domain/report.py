from __future__ import annotations

import csv
import io
import json
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from app.shared.errors import BusinessRuleViolation


@dataclass(frozen=True)
class ReportItem:
    category: str
    status: str
    found_on: date
    returned_at: datetime | None


@dataclass(frozen=True)
class CategoryBreakdown:
    category: str
    reported: int
    returned: int
    still_stored: int


@dataclass(frozen=True)
class MonthlyReport:
    year: int
    month: int
    items_reported: int
    items_returned: int
    items_still_stored: int
    average_days_to_return: float | None
    by_category: tuple[CategoryBreakdown, ...]


@dataclass(frozen=True)
class ExportedReport:
    report: MonthlyReport
    content: str
    media_type: str
    filename: str


def _safe_csv(value: str) -> str:
    stripped = value.lstrip()
    if stripped and stripped[0] in ("=", "+", "-", "@"):
        return "'" + value
    if value and value[0] in ("\t", "\r"):
        return "'" + value
    return value


class MonthlyReportGenerator(ABC):
    media_type: str
    extension: str

    def generate(self, items: Sequence[ReportItem], year: int, month: int) -> ExportedReport:
        self._validate_period(year, month)
        report = self._build_report(items, year, month)
        content = self._render(report)
        filename = f"laf-report-{year:04d}-{month:02d}.{self.extension}"
        return ExportedReport(report=report, content=content, media_type=self.media_type, filename=filename)

    def _validate_period(self, year: int, month: int) -> None:
        if year < 2000 or year > 2100:
            raise BusinessRuleViolation("Year must be between 2000 and 2100")
        if month < 1 or month > 12:
            raise BusinessRuleViolation("Month must be between 1 and 12")

    def _build_report(self, items: Sequence[ReportItem], year: int, month: int) -> MonthlyReport:
        reported = [i for i in items if i.found_on.year == year and i.found_on.month == month]
        returned = [
            i for i in items
            if i.status == "RETURNED"
            and i.returned_at is not None
            and i.returned_at.year == year
            and i.returned_at.month == month
        ]
        still_stored = sum(1 for i in reported if i.status != "RETURNED")
        days = [max(0, (i.returned_at.date() - i.found_on).days) for i in returned if i.returned_at is not None]
        avg_days = round(sum(days) / len(days), 2) if days else None

        categories = sorted({i.category.strip().lower() for i in reported + returned if i.category.strip()})
        breakdown = tuple(
            CategoryBreakdown(
                category=cat,
                reported=sum(1 for i in reported if i.category.strip().lower() == cat),
                returned=sum(1 for i in returned if i.category.strip().lower() == cat),
                still_stored=sum(
                    1 for i in reported if i.category.strip().lower() == cat and i.status != "RETURNED"
                ),
            )
            for cat in categories
        )
        return MonthlyReport(
            year=year,
            month=month,
            items_reported=len(reported),
            items_returned=len(returned),
            items_still_stored=still_stored,
            average_days_to_return=avg_days,
            by_category=breakdown,
        )

    @abstractmethod
    def _render(self, report: MonthlyReport) -> str: ...


class JsonReportGenerator(MonthlyReportGenerator):
    media_type = "application/json"
    extension = "json"

    def _render(self, report: MonthlyReport) -> str:
        payload = {
            "year": report.year,
            "month": report.month,
            "items_reported": report.items_reported,
            "items_returned": report.items_returned,
            "items_still_stored": report.items_still_stored,
            "average_days_to_return": report.average_days_to_return,
            "by_category": [
                {
                    "category": c.category,
                    "reported": c.reported,
                    "returned": c.returned,
                    "still_stored": c.still_stored,
                }
                for c in report.by_category
            ],
        }
        return json.dumps(payload, indent=2)


class CsvReportGenerator(MonthlyReportGenerator):
    media_type = "text/csv; charset=utf-8"
    extension = "csv"

    def _render(self, report: MonthlyReport) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        period = f"{report.year:04d}-{report.month:02d}"
        avg = "" if report.average_days_to_return is None else f"{report.average_days_to_return:.2f}"
        writer.writerow(["period", "category", "items_reported", "items_returned", "items_still_stored", "average_days_to_return"])
        writer.writerow([period, "ALL", report.items_reported, report.items_returned, report.items_still_stored, avg])
        for c in report.by_category:
            writer.writerow([period, _safe_csv(c.category), c.reported, c.returned, c.still_stored, ""])
        return buf.getvalue()


REPORT_GENERATORS: dict[str, MonthlyReportGenerator] = {
    "json": JsonReportGenerator(),
    "csv": CsvReportGenerator(),
}


def get_generator(fmt: str) -> MonthlyReportGenerator:
    key = fmt.strip().lower()
    if key not in REPORT_GENERATORS:
        raise BusinessRuleViolation(f"Unsupported report format: {fmt}")
    return REPORT_GENERATORS[key]
