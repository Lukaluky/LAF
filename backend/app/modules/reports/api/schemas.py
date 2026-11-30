from pydantic import BaseModel

from app.modules.reports.domain.report import MonthlyReport


class CategoryStatsOut(BaseModel):
    category: str
    reported: int
    returned: int
    still_stored: int


class MonthlyReportOut(BaseModel):
    year: int
    month: int
    items_reported: int
    items_returned: int
    items_still_stored: int
    average_days_to_return: float | None
    by_category: list[CategoryStatsOut]

    @classmethod
    def build(cls, report: MonthlyReport) -> "MonthlyReportOut":
        return cls(
            year=report.year,
            month=report.month,
            items_reported=report.items_reported,
            items_returned=report.items_returned,
            items_still_stored=report.items_still_stored,
            average_days_to_return=report.average_days_to_return,
            by_category=[
                CategoryStatsOut(
                    category=c.category,
                    reported=c.reported,
                    returned=c.returned,
                    still_stored=c.still_stored,
                )
                for c in report.by_category
            ],
        )
