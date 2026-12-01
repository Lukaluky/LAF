from fastapi import APIRouter, Depends, Query, Response

from app.dependencies import get_report_service
from app.modules.reports.api.schemas import MonthlyReportOut
from app.modules.reports.application.service import ReportService
from app.shared.auth import CurrentUser, get_current_user

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/monthly", response_model=MonthlyReportOut, summary="Monthly lost-and-found report (FR7)")
def get_monthly_report(
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    user: CurrentUser = Depends(get_current_user),
    reports: ReportService = Depends(get_report_service),
):
    return MonthlyReportOut.build(reports.monthly_summary(user, year, month))


@router.get("/monthly/export", summary="Export monthly report as CSV or JSON (FR7)")
def export_monthly_report(
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    format: str = Query("csv"),
    user: CurrentUser = Depends(get_current_user),
    reports: ReportService = Depends(get_report_service),
):
    exported = reports.export_monthly(user, year, month, format)
    return Response(
        content=exported.content,
        media_type=exported.media_type,
        headers={"Content-Disposition": f'attachment; filename="{exported.filename}"'},
    )
