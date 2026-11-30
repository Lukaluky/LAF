import csv
import io
import json
from datetime import date, datetime, timezone

import pytest

from app.modules.audit.application.service import AuditService
from app.modules.items.application.service import ReportFoundItem
from app.modules.items.domain.states import ItemStatus
from app.modules.reports.application.service import ReportService
from app.modules.reports.domain.report import (
    CsvReportGenerator,
    JsonReportGenerator,
    ReportItem,
)
from app.shared.auth import CurrentUser, Role, issue_token
from app.shared.errors import BusinessRuleViolation, PermissionDenied
from tests.conftest import FINDER, OWNER, STAFF, login, register


def _report_service(world) -> ReportService:
    return ReportService(world.items, AuditService(world.audit_repo))


def test_monthly_report_aggregates_counts_and_average_days(world):
    stored = world.items.report_found(
        FINDER,
        ReportFoundItem(
            title="Black backpack",
            category="Bags",
            location_found="Library",
            found_on=date(2026, 11, 1),
            private_details="Initials A.K.",
        ),
    )
    returned = world.items.report_found(
        FINDER,
        ReportFoundItem(
            title="Silver keys",
            category="Keys",
            location_found="Block A",
            found_on=date(2026, 11, 2),
            private_details="Keychain tag 42",
        ),
    )
    other_month = world.items.report_found(
        FINDER,
        ReportFoundItem(
            title="Old umbrella",
            category="Accessories",
            location_found="Canteen",
            found_on=date(2026, 10, 15),
            private_details="Broken handle",
        ),
    )

    stored_row = world.item_repo._rows[returned.id]
    stored_row.status = ItemStatus.RETURNED
    stored_row.returned_to = OWNER.id
    stored_row.returned_at = datetime(2026, 11, 6, 10, 0, tzinfo=timezone.utc)

    report = _report_service(world).monthly_summary(STAFF, 2026, 11)

    assert report.year == 2026
    assert report.month == 11
    assert report.items_reported == 2
    assert report.items_returned == 1
    assert report.items_still_stored == 1
    assert report.average_days_to_return == 4.0
    assert [(c.category, c.reported, c.returned, c.still_stored) for c in report.by_category] == [
        ("bags", 1, 0, 1),
        ("keys", 1, 1, 0),
    ]
    assert stored.id != other_month.id


def test_csv_and_json_generators_produce_matching_metrics():
    items = [
        ReportItem("bags", "AVAILABLE", date(2026, 11, 1), None),
        ReportItem("bags", "RETURNED", date(2026, 11, 3), datetime(2026, 11, 6, 12, 0, tzinfo=timezone.utc)),
        ReportItem("phones", "RETURNED", date(2026, 11, 10), datetime(2026, 11, 15, 9, 0, tzinfo=timezone.utc)),
    ]

    json_out = JsonReportGenerator().generate(items, 2026, 11)
    csv_out = CsvReportGenerator().generate(items, 2026, 11)

    assert json_out.media_type == "application/json"
    assert json_out.filename == "laf-report-2026-11.json"
    parsed_json = json.loads(json_out.content)
    assert parsed_json["items_reported"] == 3
    assert parsed_json["items_returned"] == 2
    assert parsed_json["items_still_stored"] == 1
    assert parsed_json["average_days_to_return"] == 4.0

    assert csv_out.media_type == "text/csv; charset=utf-8"
    assert csv_out.filename == "laf-report-2026-11.csv"
    rows = list(csv.reader(io.StringIO(csv_out.content)))
    assert rows[0] == ["period", "category", "items_reported", "items_returned", "items_still_stored", "average_days_to_return"]
    assert rows[1] == ["2026-11", "ALL", "3", "2", "1", "4.00"]
    assert rows[2] == ["2026-11", "bags", "2", "1", "1", ""]
    assert rows[3] == ["2026-11", "phones", "1", "1", "0", ""]


def test_empty_month_returns_zero_counts_and_none_average(world):
    exported = _report_service(world).export_monthly(STAFF, 2026, 1, "csv")
    assert exported.report.items_reported == 0
    assert exported.report.items_returned == 0
    assert exported.report.items_still_stored == 0
    assert exported.report.average_days_to_return is None
    assert exported.report.by_category == ()
    rows = list(csv.reader(io.StringIO(exported.content)))
    assert rows == [
        ["period", "category", "items_reported", "items_returned", "items_still_stored", "average_days_to_return"],
        ["2026-01", "ALL", "0", "0", "0", ""],
    ]


def test_cross_month_return_counts_return_in_handover_month():
    items = [
        ReportItem("electronics", "RETURNED", date(2026, 10, 30), datetime(2026, 11, 2, 14, 0, tzinfo=timezone.utc)),
    ]
    oct_report = JsonReportGenerator().generate(items, 2026, 10).report
    nov_report = JsonReportGenerator().generate(items, 2026, 11).report

    assert oct_report.items_reported == 1
    assert oct_report.items_returned == 0
    assert oct_report.items_still_stored == 0

    assert nov_report.items_reported == 0
    assert nov_report.items_returned == 1
    assert nov_report.average_days_to_return == 3.0


@pytest.mark.parametrize(
    "year,month,fmt",
    [
        (1999, 11, "json"),
        (2101, 11, "json"),
        (2026, 0, "json"),
        (2026, 13, "csv"),
        (2026, 11, "xml"),
    ],
)
def test_invalid_period_or_format_raises_business_rule_violation(world, year, month, fmt):
    with pytest.raises(BusinessRuleViolation):
        _report_service(world).export_monthly(STAFF, year, month, fmt)


def test_non_staff_cannot_generate_report_and_denial_is_audited(world):
    with pytest.raises(PermissionDenied):
        _report_service(world).monthly_summary(OWNER, 2026, 11)

    assert len(world.audit_repo.entries) == 1
    entry = world.audit_repo.entries[0]
    assert (entry.actor_id, entry.action, entry.target, entry.outcome) == (
        OWNER.id,
        "generate_monthly_report",
        "report:2026-11",
        "denied",
    )


def test_csv_formula_injection_is_neutralized():
    items = [
        ReportItem("=CMD|'/C calc'!A0", "AVAILABLE", date(2026, 11, 5), None),
        ReportItem("+SUM(A1:A2)", "AVAILABLE", date(2026, 11, 6), None),
    ]
    exported = CsvReportGenerator().generate(items, 2026, 11)
    rows = list(csv.reader(io.StringIO(exported.content)))
    categories = [r[1] for r in rows[2:]]
    assert categories == ["'+sum(a1:a2)", "'=cmd|'/c calc'!a0"]


def test_monthly_report_and_csv_export_over_http(client):
    finder = register(client, "220107137")
    owner = register(client, "220107143")
    staff = login(client, "staff", "staff12345")
    admin_token = issue_token(CurrentUser("admin-01", Role.ADMIN))
    admin = {"Authorization": f"Bearer {admin_token}"}

    today = datetime.now(timezone.utc).date()
    secret_note = "Secret passport number 998877"

    item1 = client.post(
        "/items",
        headers=finder,
        json={
            "title": "Black wallet",
            "category": "bags",
            "location_found": "Library",
            "found_on": today.isoformat(),
            "private_details": secret_note,
        },
    ).json()
    client.post(
        "/items",
        headers=finder,
        json={
            "title": "Blue bottle",
            "category": "bottles",
            "location_found": "Gym",
            "found_on": today.isoformat(),
            "private_details": "Sticker on bottom",
        },
    )

    claim = client.post(
        f"/items/{item1['id']}/claims",
        headers=owner,
        json={"proof": "Passport number 998877 is inside"},
    ).json()
    client.post(f"/claims/{claim['id']}/approve", headers=staff)

    url = f"/reports/monthly?year={today.year}&month={today.month}"
    export_url = f"/reports/monthly/export?year={today.year}&month={today.month}&format=csv"

    assert client.get(url).status_code == 401
    assert client.get(url, headers=owner).status_code == 403
    assert client.get(export_url, headers=owner).status_code == 403

    audit = client.get("/audit", headers=staff).json()
    denied_reports = [a for a in audit if a["action"] == "generate_monthly_report" and a["outcome"] == "denied"]
    assert len(denied_reports) == 2

    res = client.get(url, headers=admin)
    assert res.status_code == 200
    body = res.json()
    assert body["items_reported"] == 2
    assert body["items_returned"] == 1
    assert body["items_still_stored"] == 1
    assert body["average_days_to_return"] == 0.0
    assert secret_note not in res.text

    csv_res = client.get(export_url, headers=staff)
    assert csv_res.status_code == 200
    assert csv_res.headers["content-type"].startswith("text/csv")
    assert f"laf-report-{today.year:04d}-{today.month:02d}.csv" in csv_res.headers["content-disposition"]
    assert secret_note not in csv_res.text
    csv_rows = list(csv.reader(io.StringIO(csv_res.text)))
    assert csv_rows[1] == [f"{today.year:04d}-{today.month:02d}", "ALL", "2", "1", "1", "0.00"]

    assert client.get(f"/reports/monthly?year={today.year}&month=13", headers=staff).status_code == 422
    assert client.get(f"/reports/monthly/export?year={today.year}&month={today.month}&format=xml", headers=staff).status_code == 409
